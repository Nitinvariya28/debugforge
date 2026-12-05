"""Pure deterministic scoring engine for DebugForge diagnostic reports."""

from __future__ import annotations

from dataclasses import dataclass, field


DEFAULT_SEVERITY_WEIGHTS: dict[str, int] = {
    "Critical": 5,
    "High": 3,
    "Medium": 2,
    "Low": 1,
}

DEFAULT_ANCHOR_SHARES: dict[int, float] = {
    4: 1.0,
    3: 0.9,
    2: 0.7,
    1: 0.4,
    0: 0.0,
}


@dataclass(frozen=True)
class FindingSpec:
    finding_key: str
    severity: str
    category: str


@dataclass(frozen=True)
class JudgeOutputData:
    finding_credits: dict[str, float]  # finding_key -> 1.0 | 0.5 | 0.0
    criteria_anchors: dict[str, int]  # criterion -> 0..4
    false_positives: list[dict[str, str]] = field(default_factory=list)
    empty_sections: set[str] = field(default_factory=set)
    strengths: list[str] = field(default_factory=list)
    notes: str = ""


@dataclass(frozen=True)
class ScoringConfig:
    pass_mark: float = 90.0
    critical_gate: bool = True
    false_positive_deduction: float = 2.0
    severity_weights: dict[str, int] = field(default_factory=lambda: dict(DEFAULT_SEVERITY_WEIGHTS))
    anchor_shares: dict[int, float] = field(default_factory=lambda: dict(DEFAULT_ANCHOR_SHARES))


@dataclass(frozen=True)
class ScoreResult:
    total: float
    marks: dict[str, float]
    gate_applied: bool
    passed: bool
    matched_count: int
    total_reference_count: int
    missed_categories: list[str]


def score_report(
    judge: JudgeOutputData,
    rubric_weights: dict[str, float],
    findings: list[FindingSpec],
    config: ScoringConfig,
) -> ScoreResult:
    """Compute exact rubric score, Critical Gate, and pass/fail deterministically in pure Python."""
    weights = config.severity_weights
    wsum = sum(weights.get(f.severity, 1) for f in findings)
    wcov = sum(weights.get(f.severity, 1) * float(judge.finding_credits.get(f.finding_key, 0.0)) for f in findings)

    coverage_max = float(rubric_weights.get("coverage", 0.0))
    marks: dict[str, float] = {
        "coverage": round(coverage_max * (wcov / wsum), 4) if wsum > 0 else 0.0,
    }

    for criterion, max_marks in rubric_weights.items():
        if criterion == "coverage":
            continue
        if criterion in judge.empty_sections:
            level = 0
        else:
            level = max(0, min(4, int(judge.criteria_anchors.get(criterion, 0))))
        share = config.anchor_shares.get(level, 0.0)
        marks[criterion] = round(float(max_marks) * share, 4)

    if "technical_correctness" in marks:
        fp_deduction = len(judge.false_positives) * config.false_positive_deduction
        marks["technical_correctness"] = max(0.0, round(marks["technical_correctness"] - fp_deduction, 4))

    total = round(sum(marks.values()), 1)

    gate_applied = config.critical_gate and any(
        f.severity == "Critical" and float(judge.finding_credits.get(f.finding_key, 0.0)) == 0.0
        for f in findings
    )
    if gate_applied:
        cap = round(config.pass_mark - 0.1, 1)
        total = min(total, cap)

    passed = (total >= config.pass_mark) and (not gate_applied)
    matched_count = sum(1 for f in findings if float(judge.finding_credits.get(f.finding_key, 0.0)) > 0.0)
    missed_categories = sorted(
        {f.category for f in findings if float(judge.finding_credits.get(f.finding_key, 0.0)) == 0.0}
    )

    rounded_marks = {k: round(v, 1) for k, v in marks.items()}
    return ScoreResult(
        total=total,
        marks=rounded_marks,
        gate_applied=gate_applied,
        passed=passed,
        matched_count=matched_count,
        total_reference_count=len(findings),
        missed_categories=missed_categories,
    )
