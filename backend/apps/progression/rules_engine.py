"""Pure deterministic progression rules and XP calculation engine."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
import math


@dataclass(frozen=True)
class RuleSettings:
    grace_seconds: int = 120
    daily_cap_l1_10: int = 5
    l11_14_cooldown_hours: int = 24
    l15_cooldown_days: int = 7
    l15_attempts_90d: int = 3
    min_eligible_projects: int = 3
    pool_exhaustion_lock_days: int = 14
    base_xp_by_stage: dict[str, int] = field(
        default_factory=lambda: {
            "FOUNDATION": 100,
            "INTERMEDIATE": 200,
            "LARGE_PROJECT": 500,
            "MASTER": 1500,
        }
    )


@dataclass(frozen=True)
class AttemptRuleSnapshot:
    track_slug: str
    level_number: int
    case_source: str  # LLM | PROJECT_BANK | MASTER_PROJECT
    has_active_attempt_in_track: bool
    missing_prerequisites: list[str]
    prev_level_passed: bool
    starts_last_24h: int
    l15_attempts_last_90d: int
    locked_until: datetime | None
    projects_eligible_count: int
    has_unseen_project_pair: bool


@dataclass(frozen=True)
class StartDecision:
    allowed: bool
    error_code: str | None = None
    http_status: int = 200
    message: str = ""
    details: dict[str, object] = field(default_factory=dict)


def can_start_attempt(
    snapshot: AttemptRuleSnapshot,
    rules: RuleSettings,
    now_utc: datetime,
) -> StartDecision:
    """Evaluate all eligibility, prerequisite, cap, and cooldown gates without DB side effects."""
    if snapshot.has_active_attempt_in_track:
        return StartDecision(
            allowed=False,
            error_code="ACTIVE_ATTEMPT_EXISTS",
            http_status=409,
            message="Finish or close your active attempt in this track before starting another.",
        )

    if snapshot.missing_prerequisites:
        return StartDecision(
            allowed=False,
            error_code="PREREQUISITE_INCOMPLETE",
            http_status=423,
            message="Complete Level 5 in all prerequisite tracks first.",
            details={"missing_prerequisites": snapshot.missing_prerequisites},
        )

    if snapshot.level_number > 1 and not snapshot.prev_level_passed:
        return StartDecision(
            allowed=False,
            error_code="LEVEL_LOCKED",
            http_status=423,
            message=f"Pass Level {snapshot.level_number - 1} before starting Level {snapshot.level_number}.",
        )

    if snapshot.locked_until is not None and snapshot.locked_until > now_utc:
        return StartDecision(
            allowed=False,
            error_code="COOLDOWN_ACTIVE",
            http_status=423,
            message=f"Cooldown active until {snapshot.locked_until.isoformat()}.",
            details={"locked_until": snapshot.locked_until.isoformat()},
        )

    if snapshot.case_source == "LLM":
        if snapshot.starts_last_24h >= rules.daily_cap_l1_10:
            return StartDecision(
                allowed=False,
                error_code="DAILY_CAP_REACHED",
                http_status=423,
                message=f"Daily limit of {rules.daily_cap_l1_10} attempts in 24h reached for this level.",
                details={"daily_cap": rules.daily_cap_l1_10},
            )
    elif snapshot.case_source == "PROJECT_BANK":
        if snapshot.projects_eligible_count < rules.min_eligible_projects:
            return StartDecision(
                allowed=False,
                error_code="TRACK_NOT_READY",
                http_status=423,
                message="Track does not yet have enough eligible bank projects.",
                details={
                    "eligible": snapshot.projects_eligible_count,
                    "required": rules.min_eligible_projects,
                },
            )
        if not snapshot.has_unseen_project_pair:
            return StartDecision(
                allowed=False,
                error_code="POOL_EXHAUSTED",
                http_status=423,
                message="All eligible projects for this brief level have been attempted.",
            )
    elif snapshot.case_source == "MASTER_PROJECT":
        if snapshot.l15_attempts_last_90d >= rules.l15_attempts_90d:
            return StartDecision(
                allowed=False,
                error_code="ATTEMPT_CAP_90D_REACHED",
                http_status=423,
                message=f"Maximum {rules.l15_attempts_90d} Master attempts per 90 days reached.",
                details={"limit": rules.l15_attempts_90d},
            )
        if not snapshot.has_unseen_project_pair:
            return StartDecision(
                allowed=False,
                error_code="POOL_EXHAUSTED",
                http_status=423,
                message="No unseen Master project configured for this track.",
            )

    return StartDecision(allowed=True)


def compute_xp_award(
    stage: str,
    rules: RuleSettings,
    hints_used: int,
    is_first_try: bool,
) -> int:
    """Compute final XP with hint penalty (-10% each, min 50%) and +25% first-try bonus."""
    base = Decimal(rules.base_xp_by_stage.get(stage, 100))
    hint_factor = max(Decimal("0.50"), Decimal("1.00") - Decimal("0.10") * max(0, hints_used))
    bonus_factor = Decimal("1.25") if is_first_try else Decimal("1.00")
    return math.floor(base * hint_factor * bonus_factor)
