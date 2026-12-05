"""Judge pipeline with pluggable adapter, median aggregation, and pure scoring."""

from __future__ import annotations

from decimal import Decimal
import json
import statistics
import time
from typing import Any, Protocol

from django.db import transaction
from django.utils import timezone

from apps.adminops.models import FlagStatus, FlagType, IntegrityFlag, LlmCallLog, LlmCallStatus
from apps.attempts.models import Attempt, AttemptCaseKind, AttemptStatus, Submission
from apps.curriculum.models import RuleConfig
from apps.evaluation.models import Evaluation, EvaluationRun, EvaluationStatus, FindingMatch
from apps.evaluation.prechecks import PrecheckReport, run_prechecks
from apps.evaluation.scoring import (
    FindingSpec,
    JudgeOutputData,
    ScoringConfig,
    score_report,
)
from apps.llm.contracts import JudgeOutput
from apps.llm.gateway import LlmGateway, get_llm_gateway
from apps.llm.prompts import render_prompt
from apps.progression.models import LevelProgress, ProgressState
from apps.progression.services import apply_evaluation_progression
from apps.projectbank.models import ReferenceFinding
from apps.vectorstore.services import record_and_check_report_similarity


class JudgeAdapter(Protocol):
    model_name: str
    prompt_version: str
    logs_internally: bool

    def evaluate_once(
        self,
        *,
        attempt: Attempt,
        content_json: dict[str, Any],
        reference_findings: list[ReferenceFinding],
        rubric_weights: dict[str, float],
        precheck: PrecheckReport,
        run_no: int,
    ) -> dict[str, Any]:
        """Execute one structured judge pass returning JSON-compatible dict."""


class DeterministicLocalJudge:
    """Zero-API-key deterministic judge matching learner findings against reference evidence."""

    model_name = "local-deterministic-judge-v1"
    prompt_version = "v1"
    logs_internally = False

    def evaluate_once(
        self,
        *,
        attempt: Attempt,
        content_json: dict[str, Any],
        reference_findings: list[ReferenceFinding],
        rubric_weights: dict[str, float],
        precheck: PrecheckReport,
        run_no: int,
    ) -> dict[str, Any]:
        learner_findings = content_json.get("findings") or []
        corpus_parts = [str(content_json.get("case_summary") or "")]
        for item in learner_findings:
            corpus_parts.append(
                " ".join(
                    str(item.get(k) or "")
                    for k in ("title", "location", "root_cause", "expected_vs_actual", "impact", "correction", "prevention")
                )
            )
        full_text = " ".join(corpus_parts).lower()

        matches: list[dict[str, Any]] = []
        for rf in reference_findings:
            path = str((rf.evidence_json or {}).get("path") or "").lower()
            symbol = str((rf.evidence_json or {}).get("symbol") or "").lower()
            key_hit = rf.finding_key.lower() in full_text
            title_tokens = [w for w in rf.title.lower().split() if len(w) > 4][:4]
            token_hits = sum(1 for tok in title_tokens if tok in full_text)
            loc_hit = bool(path and path in full_text) or bool(symbol and symbol in full_text)

            if key_hit or (loc_hit and token_hits >= 1) or token_hits >= 3:
                credit = 1.0
                reason = "Matched evidence location and core defect concept."
            elif loc_hit or token_hits >= 1:
                credit = 0.5
                reason = "Partial match on component or symptom."
            else:
                credit = 0.0
                reason = "Reference defect not identified in report."

            matches.append(
                {
                    "finding_key": rf.finding_key,
                    "credit": credit,
                    "quote": path or rf.title[:80],
                    "reasoning": reason,
                }
            )

        matched_ratio = (
            sum(m["credit"] for m in matches) / len(reference_findings)
            if reference_findings
            else 0.0
        )
        default_anchor = 4 if matched_ratio >= 0.85 else (3 if matched_ratio >= 0.6 else (2 if matched_ratio >= 0.35 else 1))
        criteria = {}
        for crit in rubric_weights:
            if crit == "coverage":
                continue
            criteria[crit] = 0 if crit in precheck.empty_sections else default_anchor

        return {
            "matches": matches,
            "false_positives": [],
            "criteria": criteria,
            "feedback": {
                "strengths": ["Structured report sections supplied"] if learner_findings else [],
                "notes": "Evaluated via deterministic local judge adapter.",
            },
            "tokens_in": 450,
            "tokens_out": 220,
        }


class LlmJudgeAdapter:
    """Production LLM Judge adapter isolating learner input inside untrusted XML tags."""

    prompt_version = "v1"
    logs_internally = True

    def __init__(self, gateway: LlmGateway):
        self.gateway = gateway
        self.model_name = gateway.model_for_purpose("JUDGE")

    def evaluate_once(
        self,
        *,
        attempt: Attempt,
        content_json: dict[str, Any],
        reference_findings: list[ReferenceFinding],
        rubric_weights: dict[str, float],
        precheck: PrecheckReport,
        run_no: int,
    ) -> dict[str, Any]:
        """Run one structured Judge pass via configured LlmGateway."""
        criteria_keys = ", ".join(k for k in rubric_weights if k != "coverage")
        refs_payload = [
            {
                "finding_key": rf.finding_key,
                "title": rf.title,
                "category": rf.category,
                "severity": rf.severity,
                "evidence_ref": rf.evidence_json,
                "root_cause": rf.root_cause_md,
                "accepted_fixes": rf.accepted_fixes_md,
            }
            for rf in reference_findings
        ]
        prompt = render_prompt(
            "judge",
            version=self.prompt_version,
            criteria_keys=criteria_keys,
            reference_findings_json=json.dumps(refs_payload, ensure_ascii=False),
            learner_report_json=json.dumps(content_json, ensure_ascii=False),
        )
        res = self.gateway.call_structured(
            purpose="JUDGE",
            prompt=prompt,
            response_model=JudgeOutput,
            system_instruction="Strictly compare learner evidence against reference findings and return JSON only.",
            attempt=attempt,
            prompt_version=self.prompt_version,
        )
        out: JudgeOutput = res.parsed  # type: ignore[assignment]
        return {
            "matches": [
                {
                    "finding_key": m.finding_key,
                    "credit": m.credit,
                    "quote": m.quote,
                    "reasoning": m.reason,
                }
                for m in out.matches
            ],
            "false_positives": [
                {"learner_finding": fp.learner_finding, "reason": fp.reason}
                for fp in out.false_positives
            ],
            "additional_valid_findings": [a.model_dump() for a in out.additional_valid_findings],
            "criteria": out.criteria.model_dump(exclude_none=True),
            "feedback": out.feedback.model_dump(),
            "tokens_in": res.tokens_in,
            "tokens_out": res.tokens_out,
        }


def mark_attempt_eval_error(attempt_id) -> None:
    """Persist non-penalizing EVAL_ERROR state after LLM failure outside failed transaction."""
    with transaction.atomic():
        attempt = Attempt.objects.select_for_update().get(pk=attempt_id)
        attempt.status = AttemptStatus.EVAL_ERROR
        attempt.counted = False
        attempt.active_lock_key = None
        attempt.save(update_fields=["status", "counted", "active_lock_key"])
        LevelProgress.objects.filter(
            user=attempt.user,
            track=attempt.track,
            level=attempt.level,
            state=ProgressState.IN_PROGRESS,
        ).update(state=ProgressState.AVAILABLE)


def _load_scoring_config(attempt: Attempt) -> ScoringConfig:
    raw = {rc.key: rc.value_json for rc in RuleConfig.objects.filter(is_active=True)}
    pass_mark = float(
        attempt.level.pass_mark_override
        if attempt.level.pass_mark_override is not None
        else attempt.level.rubric.pass_mark
    )
    anchor_raw = raw.get("anchor_share_map", {"4": 1.0, "3": 0.9, "2": 0.7, "1": 0.4, "0": 0.0})
    anchor_shares = {int(k): float(v) for k, v in anchor_raw.items()}
    return ScoringConfig(
        pass_mark=pass_mark,
        critical_gate=bool(raw.get("critical_gate", {}).get("enabled", True)),
        false_positive_deduction=float(raw.get("false_positive_deduction", {}).get("value", 2.0)),
        severity_weights=raw.get("severity_weights", {"Critical": 5, "High": 3, "Medium": 2, "Low": 1}),
        anchor_shares=anchor_shares,
    )


def _reference_findings_for_attempt(attempt: Attempt) -> list[ReferenceFinding]:
    if attempt.case_kind == AttemptCaseKind.LLM_CASE and attempt.llm_case_id:
        return list(ReferenceFinding.objects.filter(llm_case_id=attempt.llm_case_id).order_by("finding_key"))
    if attempt.assignment_id:
        proj = attempt.assignment.project
        brief_lvl = attempt.assignment.brief_level
        all_rf = list(ReferenceFinding.objects.filter(project=proj).order_by("finding_key"))
        return [rf for rf in all_rf if brief_lvl in (rf.brief_levels_json or [])]
    return []


def _to_judge_output(raw_run: dict[str, Any], empty_sections: set[str]) -> JudgeOutputData:
    credits = {m["finding_key"]: float(m["credit"]) for m in raw_run.get("matches", [])}
    return JudgeOutputData(
        finding_credits=credits,
        criteria_anchors={k: int(v) for k, v in (raw_run.get("criteria") or {}).items()},
        false_positives=list(raw_run.get("false_positives") or []),
        empty_sections=empty_sections,
        strengths=list((raw_run.get("feedback") or {}).get("strengths") or []),
        notes=str((raw_run.get("feedback") or {}).get("notes") or ""),
    )


def _median_runs(
    raw_runs: list[dict[str, Any]],
    finding_specs: list[FindingSpec],
    rubric_weights: dict[str, float],
    empty_sections: set[str],
) -> JudgeOutputData:
    credits: dict[str, float] = {}
    for spec in finding_specs:
        vals = [
            next(
                (float(m["credit"]) for m in r.get("matches", []) if m["finding_key"] == spec.finding_key),
                0.0,
            )
            for r in raw_runs
        ]
        credits[spec.finding_key] = float(statistics.median(vals))

    anchors: dict[str, int] = {}
    for crit in rubric_weights:
        if crit == "coverage":
            continue
        vals = [int((r.get("criteria") or {}).get(crit, 0)) for r in raw_runs]
        anchors[crit] = int(round(statistics.median(vals)))

    base = raw_runs[0]
    return JudgeOutputData(
        finding_credits=credits,
        criteria_anchors=anchors,
        false_positives=list(base.get("false_positives") or []),
        empty_sections=empty_sections,
        strengths=list((base.get("feedback") or {}).get("strengths") or []),
        notes=str((base.get("feedback") or {}).get("notes") or ""),
    )


@transaction.atomic
def evaluate_submission(
    attempt: Attempt,
    submission: Submission,
    adapter: JudgeAdapter | None = None,
) -> Evaluation:
    """Execute pre-checks, 1-or-3 Judge passes, pure score_report(), and progression update."""
    if adapter is None:
        gw = get_llm_gateway()
        adapter = LlmJudgeAdapter(gw) if gw is not None else DeterministicLocalJudge()
    now = timezone.now()
    manifest_paths: set[str] | None = None
    if attempt.assignment_id:
        manifest_paths = set((attempt.assignment.project.manifest_json or {}).keys())

    precheck = run_prechecks(attempt, submission.content_json, manifest_paths=manifest_paths)
    ref_findings = _reference_findings_for_attempt(attempt)
    specs = [FindingSpec(f.finding_key, f.severity, f.category) for f in ref_findings]
    rubric = attempt.level.rubric
    rubric_weights = {k: float(v) for k, v in (rubric.weights_json or {}).items()}
    scoring_cfg = _load_scoring_config(attempt)

    is_project = attempt.case_kind in (AttemptCaseKind.PROJECT_BANK, AttemptCaseKind.MASTER_PROJECT)
    initial_runs = 3 if is_project else 1
    raw_runs: list[dict[str, Any]] = []
    run_scores: list[float] = []

    def _exec_run(run_no: int) -> None:
        t0 = time.monotonic()
        raw = adapter.evaluate_once(
            attempt=attempt,
            content_json=submission.content_json,
            reference_findings=ref_findings,
            rubric_weights=rubric_weights,
            precheck=precheck,
            run_no=run_no,
        )
        raw["latency_ms"] = max(1, int((time.monotonic() - t0) * 1000))
        raw_runs.append(raw)
        res = score_report(_to_judge_output(raw, precheck.empty_sections), rubric_weights, specs, scoring_cfg)
        run_scores.append(res.total)

    for idx in range(1, initial_runs + 1):
        _exec_run(idx)

    # Borderline L1-10 expansion (86.0 - 93.9) -> expand to 3 runs
    if not is_project and 86.0 <= run_scores[0] <= 93.9:
        for idx in (2, 3):
            _exec_run(idx)

    aggregated = (
        _median_runs(raw_runs, specs, rubric_weights, precheck.empty_sections)
        if len(raw_runs) > 1
        else _to_judge_output(raw_runs[0], precheck.empty_sections)
    )
    final_res = score_report(aggregated, rubric_weights, specs, scoring_cfg)
    spread = round(max(run_scores) - min(run_scores), 1) if len(run_scores) > 1 else None

    if spread is not None and spread > 8.0:
        IntegrityFlag.objects.create(
            attempt=attempt,
            user=attempt.user,
            flag_type=FlagType.JUDGE_SPREAD,
            details_json={"run_scores": run_scores, "spread": spread},
            status=FlagStatus.OPEN,
        )

    evaluation = Evaluation.objects.create(
        submission=submission,
        rubric=rubric,
        rubric_version=rubric.version,
        criteria_json=final_res.marks,
        total_score=Decimal(str(final_res.total)),
        passed=final_res.passed,
        gate_applied=final_res.gate_applied,
        spread_marks=Decimal(str(spread)) if spread is not None else None,
        feedback_json={
            "strengths": aggregated.strengths,
            "missed_categories": final_res.missed_categories,
            "false_positives": aggregated.false_positives,
            "matched_count": final_res.matched_count,
            "total_reference_count": final_res.total_reference_count,
            "notes": aggregated.notes,
        },
        status=EvaluationStatus.COMPLETED,
        evaluated_at=now,
    )

    for idx, raw in enumerate(raw_runs, start=1):
        EvaluationRun.objects.create(
            evaluation=evaluation,
            run_no=idx,
            model=adapter.model_name,
            prompt_version=adapter.prompt_version,
            raw_json=raw,
            tokens_in=int(raw.get("tokens_in", 0)),
            tokens_out=int(raw.get("tokens_out", 0)),
            latency_ms=int(raw.get("latency_ms", 1)),
        )
        if not getattr(adapter, "logs_internally", False):
            LlmCallLog.objects.create(
                attempt=attempt,
                purpose="JUDGE",
                model=adapter.model_name,
                prompt_version=adapter.prompt_version,
                tokens_in=int(raw.get("tokens_in", 0)),
                tokens_out=int(raw.get("tokens_out", 0)),
                latency_ms=int(raw.get("latency_ms", 1)),
                status=LlmCallStatus.SUCCESS,
            )

    matches_by_key: dict[str, dict[str, Any]] = {}
    for raw in raw_runs:
        for m in raw.get("matches", []):
            matches_by_key.setdefault(m["finding_key"], m)

    for rf in ref_findings:
        credit_val = Decimal(str(aggregated.finding_credits.get(rf.finding_key, 0.0)))
        sample = matches_by_key.get(rf.finding_key, {})
        FindingMatch.objects.create(
            evaluation=evaluation,
            reference_finding=rf,
            credit=credit_val,
            quote=str(sample.get("quote") or ""),
            reasoning=str(sample.get("reasoning") or ""),
        )

    attempt.status = "EVALUATED"
    attempt.active_lock_key = None
    attempt.save(update_fields=["status", "active_lock_key"])

    apply_evaluation_progression(
        attempt=attempt,
        total_score=evaluation.total_score,
        passed=evaluation.passed,
        now_utc=now,
    )
    record_and_check_report_similarity(attempt=attempt, submission=submission)
    return evaluation
