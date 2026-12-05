"""Pure unit tests for rules_engine.py and scoring.py (zero DB/LLM required)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from apps.evaluation.scoring import FindingSpec, JudgeOutputData, ScoringConfig, score_report
from apps.progression.rules_engine import (
    AttemptRuleSnapshot,
    RuleSettings,
    can_start_attempt,
    compute_xp_award,
)


def _snap(**overrides) -> AttemptRuleSnapshot:
    base = {
        "track_slug": "python",
        "level_number": 1,
        "case_source": "LLM",
        "has_active_attempt_in_track": False,
        "missing_prerequisites": [],
        "prev_level_passed": True,
        "starts_last_24h": 0,
        "l15_attempts_last_90d": 0,
        "locked_until": None,
        "projects_eligible_count": 3,
        "has_unseen_project_pair": True,
    }
    base.update(overrides)
    return AttemptRuleSnapshot(**base)


def test_rules_engine_enforces_all_gates():
    now = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)
    rules = RuleSettings()

    assert can_start_attempt(_snap(has_active_attempt_in_track=True), rules, now).error_code == "ACTIVE_ATTEMPT_EXISTS"
    assert can_start_attempt(_snap(missing_prerequisites=["django"]), rules, now).error_code == "PREREQUISITE_INCOMPLETE"
    assert can_start_attempt(_snap(level_number=2, prev_level_passed=False), rules, now).error_code == "LEVEL_LOCKED"
    assert can_start_attempt(_snap(locked_until=now + timedelta(hours=2)), rules, now).error_code == "COOLDOWN_ACTIVE"
    assert can_start_attempt(_snap(starts_last_24h=5), rules, now).error_code == "DAILY_CAP_REACHED"
    assert (
        can_start_attempt(
            _snap(level_number=11, case_source="PROJECT_BANK", projects_eligible_count=2),
            rules,
            now,
        ).error_code
        == "TRACK_NOT_READY"
    )
    assert (
        can_start_attempt(
            _snap(level_number=11, case_source="PROJECT_BANK", has_unseen_project_pair=False),
            rules,
            now,
        ).error_code
        == "POOL_EXHAUSTED"
    )
    assert (
        can_start_attempt(
            _snap(level_number=15, case_source="MASTER_PROJECT", l15_attempts_last_90d=3),
            rules,
            now,
        ).error_code
        == "ATTEMPT_CAP_90D_REACHED"
    )
    assert can_start_attempt(_snap(), rules, now).allowed is True


def test_compute_xp_award_penalties_and_first_try_bonus():
    rules = RuleSettings()
    assert compute_xp_award("FOUNDATION", rules, hints_used=0, is_first_try=True) == 125
    assert compute_xp_award("FOUNDATION", rules, hints_used=2, is_first_try=False) == 80
    assert compute_xp_award("FOUNDATION", rules, hints_used=9, is_first_try=False) == 50
    assert compute_xp_award("MASTER", rules, hints_used=0, is_first_try=True) == 1875


def test_scoring_worked_l12_example_and_critical_gate():
    rubric_l12 = {
        "coverage": 35,
        "evidence_root_cause": 20,
        "technical_correctness": 10,
        "impact_risk": 15,
        "correction": 15,
        "prevention_clarity": 5,
    }
    findings = [
        FindingSpec("F1", "High", "security_privacy"),
        FindingSpec("F2", "High", "state_lifecycle"),
        FindingSpec("F3", "Medium", "api_contract"),
        FindingSpec("F4", "Medium", "performance_scale"),
    ]
    # Weights: 3+3+2+2 = 10; 80% coverage = 8/10 -> full F1(3), F2(3), F3(2), miss F4(0)
    judge = JudgeOutputData(
        finding_credits={"F1": 1.0, "F2": 1.0, "F3": 1.0, "F4": 0.0},
        criteria_anchors={
            "evidence_root_cause": 3,   # 20 * 0.9 = 18.0
            "technical_correctness": 4, # 10 * 1.0 - 2.0 FP = 8.0
            "impact_risk": 3,           # 15 * 0.9 = 13.5
            "correction": 3,            # 15 * 0.9 = 13.5
            "prevention_clarity": 4,    # 5 * 1.0 = 5.0
        },
        false_positives=[{"learner_finding": "Bogus bug", "reason": "Contradicted"}],
    )
    res = score_report(judge, rubric_l12, findings, ScoringConfig(pass_mark=90.0))
    assert res.total == 86.0
    assert res.passed is False
    assert res.gate_applied is False
    assert res.missed_categories == ["performance_scale"]

    # Critical Gate caps passing total to 89.9 (L11-14) when a Critical finding gets 0.0
    crit_findings = [
        FindingSpec("C1", "Critical", "security_privacy"),
        FindingSpec("L1", "Low", "logic_edge_cases"),
    ]
    crit_judge = JudgeOutputData(
        finding_credits={"C1": 0.0, "L1": 1.0},
        criteria_anchors={
            "evidence_root_cause": 4,
            "technical_correctness": 4,
            "impact_risk": 4,
            "correction": 4,
            "prevention_clarity": 4,
        },
    )
    gated = score_report(crit_judge, rubric_l12, crit_findings, ScoringConfig(pass_mark=90.0))
    assert gated.gate_applied is True
    assert gated.passed is False
    assert gated.total <= 89.9
