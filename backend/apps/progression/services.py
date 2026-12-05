"""Transactional progression, unlock evaluation, and XP awarding services."""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import F

from apps.accounts.models import Profile
from apps.attempts.models import Attempt, AttemptStatus
from apps.catalog.models import Track
from apps.curriculum.models import CaseSource, Level, RuleConfig
from apps.gamification.services import award_achievements_on_pass
from apps.progression.models import LevelProgress, ProgressState, XpLedger, XpReason
from apps.progression.rules_engine import (
    AttemptRuleSnapshot,
    RuleSettings,
    compute_xp_award,
)
from apps.projectbank.models import LargeProject, ProjectAssignment, ProjectBrief


def load_rule_settings() -> RuleSettings:
    """Load active RuleConfig entries into a frozen RuleSettings instance."""
    raw = {
        rc.key: rc.value_json
        for rc in RuleConfig.objects.filter(is_active=True)
    }
    defaults = RuleSettings()
    return RuleSettings(
        grace_seconds=int(raw.get("grace_seconds", {}).get("value", defaults.grace_seconds)),
        daily_cap_l1_10=int(raw.get("daily_cap_l1_10", {}).get("value", defaults.daily_cap_l1_10)),
        l11_14_cooldown_hours=int(
            raw.get("l11_14_cooldown_hours", {}).get("value", defaults.l11_14_cooldown_hours)
        ),
        l15_cooldown_days=int(raw.get("l15_cooldown_days", {}).get("value", defaults.l15_cooldown_days)),
        l15_attempts_90d=int(raw.get("l15_attempts_90d", {}).get("value", defaults.l15_attempts_90d)),
        min_eligible_projects=int(
            raw.get("min_eligible_projects", {}).get("value", defaults.min_eligible_projects)
        ),
        pool_exhaustion_lock_days=int(
            raw.get("pool_exhaustion_lock_days", {}).get("value", defaults.pool_exhaustion_lock_days)
        ),
        base_xp_by_stage=raw.get("base_xp_by_stage", defaults.base_xp_by_stage),
    )


def missing_prerequisites_for_track(user, track: Track) -> list[str]:
    """Return prerequisite track slugs where the user has not yet passed Level 5."""
    prereqs = list(track.prerequisites_json or [])
    if not prereqs:
        return []
    passed_slugs = set(
        LevelProgress.objects.filter(
            user=user,
            track__slug__in=prereqs,
            level__number=5,
            state=ProgressState.PASSED,
        ).values_list("track__slug", flat=True)
    )
    return [slug for slug in prereqs if slug not in passed_slugs]


def get_eligible_bank_projects(track: Track, level: Level) -> list[LargeProject]:
    """Return validated bank/master projects eligible for this track and brief level."""
    is_master = level.case_source == CaseSource.MASTER_PROJECT
    candidates = LargeProject.objects.filter(
        status__in=["VALIDATED", "FROZEN"],
        is_master=is_master,
    ).order_by("code", "-version")
    brief_proj_ids = set(
        ProjectBrief.objects.filter(level_number=level.number).values_list("project_id", flat=True)
    )
    return [
        proj
        for proj in candidates
        if proj.id in brief_proj_ids and track.slug in (proj.eligible_tracks_json or [])
    ]


def pick_unseen_project(user, track: Track, level: Level) -> tuple[LargeProject | None, int]:
    """Pick the first unseen eligible project for (user, brief_level) at current cycle_no."""
    eligible = get_eligible_bank_projects(track, level)
    if not eligible:
        return None, 1
    seen_ids = set(
        ProjectAssignment.objects.filter(
            user=user,
            brief_level=level.number,
            cycle_no=1,
            project_id__in=[p.id for p in eligible],
        ).values_list("project_id", flat=True)
    )
    for proj in eligible:
        if proj.id not in seen_ids:
            return proj, 1
    return None, 1


def build_attempt_rule_snapshot(
    user,
    track: Track,
    level: Level,
    now_utc: datetime,
) -> AttemptRuleSnapshot:
    """Gather pure-decision inputs from DB state."""
    has_active = Attempt.objects.filter(
        user=user,
        track=track,
        status__in=[AttemptStatus.PREPARING, AttemptStatus.ACTIVE],
    ).exists()

    missing_prereqs = missing_prerequisites_for_track(user, track)

    prev_passed = True
    if level.number > 1:
        prev_passed = LevelProgress.objects.filter(
            user=user,
            track=track,
            level__number=level.number - 1,
            state=ProgressState.PASSED,
        ).exists()

    starts_24h = Attempt.objects.filter(
        user=user,
        track=track,
        level=level,
        counted=True,
        created_at__gte=now_utc - timedelta(hours=24),
    ).count()

    l15_90d = Attempt.objects.filter(
        user=user,
        track=track,
        level=level,
        counted=True,
        created_at__gte=now_utc - timedelta(days=90),
    ).count()

    lp = LevelProgress.objects.filter(user=user, track=track, level=level).first()
    locked_until = lp.locked_until if lp else None

    unseen_proj, _ = (
        pick_unseen_project(user, track, level)
        if level.case_source in (CaseSource.PROJECT_BANK, CaseSource.MASTER_PROJECT)
        else (None, 1)
    )

    return AttemptRuleSnapshot(
        track_slug=track.slug,
        level_number=level.number,
        case_source=level.case_source,
        has_active_attempt_in_track=has_active,
        missing_prerequisites=missing_prereqs,
        prev_level_passed=prev_passed,
        starts_last_24h=starts_24h,
        l15_attempts_last_90d=l15_90d,
        locked_until=locked_until,
        projects_eligible_count=track.projects_eligible_count,
        has_unseen_project_pair=unseen_proj is not None,
    )


@transaction.atomic
def apply_evaluation_progression(
    attempt: Attempt,
    total_score: Decimal,
    passed: bool,
    now_utc: datetime,
    rules: RuleSettings | None = None,
) -> int:
    """Update LevelProgress, unlock next level, award XP + streak, and check achievements."""
    rules = rules or load_rule_settings()
    lp, _ = LevelProgress.objects.select_for_update().get_or_create(
        user=attempt.user,
        track=attempt.track,
        level=attempt.level,
        defaults={"state": ProgressState.AVAILABLE},
    )

    if lp.best_score is None or total_score > lp.best_score:
        lp.best_score = total_score

    xp_awarded = 0
    if passed:
        was_already_passed = lp.state == ProgressState.PASSED
        lp.state = ProgressState.PASSED
        lp.consecutive_fails = 0
        lp.locked_until = None
        if lp.passed_attempt_id is None:
            lp.passed_attempt = attempt
        lp.save()

        next_lvl = Level.objects.filter(track=attempt.track, number=attempt.level.number + 1).first()
        if next_lvl:
            next_lp, _ = LevelProgress.objects.select_for_update().get_or_create(
                user=attempt.user,
                track=attempt.track,
                level=next_lvl,
                defaults={"state": ProgressState.AVAILABLE},
            )
            if next_lp.state == ProgressState.LOCKED:
                next_lp.state = ProgressState.AVAILABLE
                next_lp.save(update_fields=["state", "updated_at"])

        if not was_already_passed and not XpLedger.objects.filter(user=attempt.user, attempt=attempt).exists():
            is_first_try = (
                Attempt.objects.filter(
                    user=attempt.user,
                    track=attempt.track,
                    level=attempt.level,
                    counted=True,
                ).count()
                == 1
            )
            hints_used = attempt.hints.count()
            xp_awarded = compute_xp_award(attempt.level.stage, rules, hints_used, is_first_try)
            reason = XpReason.FIRST_TRY_BONUS if is_first_try else XpReason.LEVEL_PASS
            XpLedger.objects.create(user=attempt.user, attempt=attempt, amount=xp_awarded, reason=reason)

            profile, _ = Profile.objects.select_for_update().get_or_create(user=attempt.user)
            today = now_utc.date()
            if profile.last_passed_date == today - timedelta(days=1):
                profile.current_streak += 1
            elif profile.last_passed_date != today:
                profile.current_streak = 1
            profile.longest_streak = max(profile.longest_streak, profile.current_streak)
            profile.last_passed_date = today
            profile.save(update_fields=["current_streak", "longest_streak", "last_passed_date", "updated_at"])
            Profile.objects.filter(pk=profile.pk).update(total_xp=F("total_xp") + xp_awarded)

        award_achievements_on_pass(attempt.user, attempt)
    else:
        lp.consecutive_fails += 1
        if lp.state == ProgressState.IN_PROGRESS:
            lp.state = ProgressState.AVAILABLE
        if attempt.level.case_source == CaseSource.PROJECT_BANK:
            lp.locked_until = now_utc + timedelta(hours=rules.l11_14_cooldown_hours)
        elif attempt.level.case_source == CaseSource.MASTER_PROJECT:
            lp.locked_until = now_utc + timedelta(days=rules.l15_cooldown_days)
        lp.save()

    return xp_awarded
