"""Database consistency audit and atomic repair utilities."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.accounts.models import Profile, User
from apps.adminops.models import AuditLog
from apps.attempts.models import Attempt, AttemptStatus
from apps.attempts.timer import enforce_if_expired
from apps.catalog.models import Track
from apps.curriculum.models import Level
from apps.evaluation.models import Evaluation
from apps.progression.models import LevelProgress, ProgressState, XpLedger, XpReason
from apps.projectbank.models import LargeProject, ProjectStatus


@dataclass
class ConsistencyReport:
    missing_profiles_created: int = 0
    xp_ledger_reconciled: int = 0
    expired_attempts_enforced: int = 0
    stale_locks_cleared: int = 0
    stale_progress_reset: int = 0
    track_counts_updated: int = 0
    details: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "missing_profiles_created": self.missing_profiles_created,
            "xp_ledger_reconciled": self.xp_ledger_reconciled,
            "expired_attempts_enforced": self.expired_attempts_enforced,
            "stale_locks_cleared": self.stale_locks_cleared,
            "stale_progress_reset": self.stale_progress_reset,
            "track_counts_updated": self.track_counts_updated,
            "total_repairs": (
                self.missing_profiles_created
                + self.xp_ledger_reconciled
                + self.expired_attempts_enforced
                + self.stale_locks_cleared
                + self.stale_progress_reset
                + self.track_counts_updated
            ),
            "details": self.details,
        }


def audit_database_issues() -> dict[str, Any]:
    """Read-only scan reporting any cross-table consistency drifts."""
    now = timezone.now()
    missing_profiles = User.objects.filter(profile__isnull=True).count()

    xp_drifts = []
    for p in Profile.objects.select_related("user"):
        ledger_sum = XpLedger.objects.filter(user=p.user).aggregate(total=Sum("amount"))["total"] or 0
        if ledger_sum != p.total_xp:
            xp_drifts.append(
                {"user_id": p.user_id, "email": p.user.email, "profile_xp": p.total_xp, "ledger_xp": ledger_sum}
            )

    expired_active = Attempt.objects.filter(status=AttemptStatus.ACTIVE, deadline_at__lt=now).count()
    stale_locks = Attempt.objects.exclude(status=AttemptStatus.ACTIVE).exclude(active_lock_key__isnull=True).count()

    track_mismatches = 0
    validated_projects = list(
        LargeProject.objects.filter(status__in=[ProjectStatus.VALIDATED, ProjectStatus.FROZEN])
    )
    proj_counts: dict[str, int] = {}
    for proj in validated_projects:
        for slug in proj.eligible_tracks_json or []:
            proj_counts[slug] = proj_counts.get(slug, 0) + 1
    for t in Track.objects.all():
        if t.projects_eligible_count != proj_counts.get(t.slug, 0):
            track_mismatches += 1

    return {
        "missing_profiles": missing_profiles,
        "xp_drifts": xp_drifts,
        "expired_active_attempts": expired_active,
        "stale_attempt_locks": stale_locks,
        "track_project_count_mismatches": track_mismatches,
        "healthy": (
            missing_profiles == 0
            and len(xp_drifts) == 0
            and expired_active == 0
            and stale_locks == 0
            and track_mismatches == 0
        ),
    }


def reconcile_database_consistency(actor: User | None = None) -> dict[str, Any]:
    """Repair detected cross-table drifts idempotently and record an AuditLog."""
    report = ConsistencyReport()
    now = timezone.now()

    # 1. Enforce any expired ACTIVE attempts first
    expired_ids = list(
        Attempt.objects.filter(status=AttemptStatus.ACTIVE, deadline_at__lt=now).values_list("id", flat=True)
    )
    for aid in expired_ids:
        enforce_if_expired(aid, now_utc=now)
        report.expired_attempts_enforced += 1
        report.details.append(f"Enforced expired attempt {str(aid)[:8]}")

    with transaction.atomic():
        # 2. Ensure every User has a Profile
        for u in User.objects.filter(profile__isnull=True):
            Profile.objects.get_or_create(user=u, defaults={"display_name": u.email.split("@")[0]})
            report.missing_profiles_created += 1
            report.details.append(f"Created missing profile for {u.email}")

        # 3. Reconcile Profile.total_xp <-> Sum(XpLedger)
        for p in Profile.objects.select_for_update().select_related("user"):
            ledger_sum = XpLedger.objects.filter(user=p.user).aggregate(total=Sum("amount"))["total"] or 0
            diff = p.total_xp - ledger_sum
            if diff != 0:
                XpLedger.objects.create(
                    user=p.user,
                    attempt=None,
                    amount=diff,
                    reason=XpReason.ADMIN_ADJUST,
                )
                report.xp_ledger_reconciled += 1
                report.details.append(
                    f"Reconciled XP ledger for {p.user.email} (+{diff} adjustment -> {p.total_xp} XP)"
                )

        # 4. Clear stale active_lock_key on non-ACTIVE attempts
        stale_qs = Attempt.objects.exclude(status=AttemptStatus.ACTIVE).exclude(active_lock_key__isnull=True)
        stale_count = stale_qs.update(active_lock_key=None)
        if stale_count:
            report.stale_locks_cleared = stale_count
            report.details.append(f"Cleared {stale_count} stale attempt lock(s)")

        # 5. Reset orphaned IN_PROGRESS LevelProgress without an ACTIVE attempt
        active_pairs = set(
            Attempt.objects.filter(status=AttemptStatus.ACTIVE).values_list("user_id", "track_id", "level_id")
        )
        for lp in LevelProgress.objects.filter(state=ProgressState.IN_PROGRESS).select_related("user", "track", "level"):
            if (lp.user_id, lp.track_id, lp.level_id) not in active_pairs:
                has_pass = Evaluation.objects.filter(
                    submission__attempt__user_id=lp.user_id,
                    submission__attempt__track_id=lp.track_id,
                    submission__attempt__level_id=lp.level_id,
                    passed=True,
                ).exists()
                lp.state = ProgressState.PASSED if has_pass else ProgressState.AVAILABLE
                lp.save(update_fields=["state", "updated_at"])
                report.stale_progress_reset += 1
                report.details.append(f"Reset stale IN_PROGRESS for {lp.user.email} {lp.track.slug} L{lp.level.number} -> {lp.state}")

        # 6. Unlock next sequential level if previous level is PASSED
        for lp in LevelProgress.objects.filter(state=ProgressState.PASSED).select_related("track", "level"):
            next_lvl = Level.objects.filter(track=lp.track, number=lp.level.number + 1).first()
            if next_lvl:
                nxt, created = LevelProgress.objects.get_or_create(
                    user_id=lp.user_id,
                    track=lp.track,
                    level=next_lvl,
                    defaults={"state": ProgressState.AVAILABLE},
                )
                if not created and nxt.state == ProgressState.LOCKED:
                    nxt.state = ProgressState.AVAILABLE
                    nxt.save(update_fields=["state", "updated_at"])

        # 7. Reconcile Track.projects_eligible_count
        counts: dict[str, int] = {}
        for proj in LargeProject.objects.filter(status__in=[ProjectStatus.VALIDATED, ProjectStatus.FROZEN]):
            for slug in proj.eligible_tracks_json or []:
                counts[slug] = counts.get(slug, 0) + 1
        for track in Track.objects.all():
            target_count = counts.get(track.slug, 0)
            if track.projects_eligible_count != target_count:
                track.projects_eligible_count = target_count
                track.save(update_fields=["projects_eligible_count"])
                report.track_counts_updated += 1
                report.details.append(f"Updated projects_eligible_count on {track.slug} -> {target_count}")

        if actor is not None:
            AuditLog.objects.create(
                actor=actor,
                action="RECONCILE_DATABASE",
                target_type="Database",
                target_id="global",
                after_json=report.as_dict(),
            )

    return report.as_dict()
