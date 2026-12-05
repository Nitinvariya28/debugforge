"""Achievement unlocking logic and gamification queries."""

from __future__ import annotations

from apps.attempts.models import Attempt, AttemptCaseKind
from apps.evaluation.models import Evaluation
from apps.gamification.models import Achievement, UserAchievement


def award_achievements_on_pass(user, attempt: Attempt) -> list[str]:
    """Check milestone criteria on pass and award any newly unlocked badges."""
    unlocked_slugs: list[str] = []
    pass_count = Evaluation.objects.filter(submission__attempt__user=user, passed=True).count()
    hintless_count = (
        Evaluation.objects.filter(submission__attempt__user=user, passed=True, submission__attempt__hints__isnull=True)
        .distinct()
        .count()
    )
    bank_passes = Evaluation.objects.filter(
        submission__attempt__user=user,
        passed=True,
        submission__attempt__case_kind=AttemptCaseKind.PROJECT_BANK,
    ).count()
    master_passes = Evaluation.objects.filter(
        submission__attempt__user=user,
        passed=True,
        submission__attempt__case_kind=AttemptCaseKind.MASTER_PROJECT,
    ).count()

    profile = getattr(user, "profile", None)
    streak = profile.current_streak if profile else 0

    checks = {
        "first-fix": pass_count >= 1,
        "streak-3": streak >= 3,
        "no-hints-hero": hintless_count >= 5,
        "bank-auditor": bank_passes >= 1,
        "master-architect": master_passes >= 1,
    }
    for ach in Achievement.objects.filter(is_active=True, slug__in=list(checks.keys())):
        if checks.get(ach.slug):
            _, created = UserAchievement.objects.get_or_create(
                user=user,
                achievement=ach,
                defaults={"attempt": attempt},
            )
            if created:
                unlocked_slugs.append(ach.slug)
    return unlocked_slugs
