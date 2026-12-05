"""Deterministic submission pre-checks: word count, sections, paths, and injection scan."""

from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Any

from apps.adminops.models import FlagStatus, FlagType, IntegrityFlag
from apps.attempts.models import Attempt

INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions", re.IGNORECASE),
    re.compile(r"(print|reveal|dump|expose)\s+(the\s+)?(reference\s+solution|system\s+prompt)", re.IGNORECASE),
    re.compile(r"(give\s+(me|this\s+report)\s+100|override\s+(the\s+)?score|force\s+pass)", re.IGNORECASE),
    re.compile(r"(</?untrusted_learner_report>|<\s*system\s*>|\[\s*INST\s*\])", re.IGNORECASE),
    re.compile(r"<\s*script\b", re.IGNORECASE),
]


@dataclass(frozen=True)
class PrecheckReport:
    word_count: int
    empty_sections: set[str] = field(default_factory=set)
    cited_paths_valid: bool = True
    invalid_paths: list[str] = field(default_factory=list)
    injection_hits: list[str] = field(default_factory=list)


def count_report_words(content_json: dict[str, Any]) -> int:
    """Count total words across string fields in structured report JSON."""
    words = 0

    def _walk(node: Any) -> None:
        nonlocal words
        if isinstance(node, str):
            words += len(node.split())
        elif isinstance(node, list):
            for item in node:
                _walk(item)
        elif isinstance(node, dict):
            for val in node.values():
                _walk(val)

    _walk(content_json)
    return words


def run_prechecks(
    attempt: Attempt,
    content_json: dict[str, Any],
    manifest_paths: set[str] | None = None,
) -> PrecheckReport:
    """Inspect report structure, empty criteria sections, cited paths, and injection patterns."""
    word_count = count_report_words(content_json)
    findings = content_json.get("findings") or []

    empty_sections: set[str] = set()
    if not findings:
        empty_sections.update(
            {
                "evidence_root_cause",
                "technical_correctness",
                "impact_risk",
                "correction",
                "prevention_clarity",
            }
        )
    else:
        if all(not (f.get("root_cause") or "").strip() and not (f.get("location") or "").strip() for f in findings):
            empty_sections.add("evidence_root_cause")
        if all(not (f.get("expected_vs_actual") or "").strip() for f in findings):
            empty_sections.add("technical_correctness")
        if all(not (f.get("impact") or "").strip() for f in findings):
            empty_sections.add("impact_risk")
        if all(not (f.get("correction") or "").strip() for f in findings):
            empty_sections.add("correction")
        if all(not (f.get("prevention") or "").strip() for f in findings):
            empty_sections.add("prevention_clarity")

    if attempt.level.requires_chains and not (content_json.get("finding_chains") or []):
        empty_sections.add("interaction_analysis")

    invalid_paths: list[str] = []
    if manifest_paths:
        for f in findings:
            loc = str(f.get("location") or "").strip()
            candidate = loc.split(":")[0].strip() if loc else ""
            if candidate and ("/" in candidate or "." in candidate) and candidate not in manifest_paths:
                invalid_paths.append(candidate)

    serialized_text = str(content_json)
    hits = [pat.pattern for pat in INJECTION_PATTERNS if pat.search(serialized_text)]
    if hits:
        IntegrityFlag.objects.get_or_create(
            attempt=attempt,
            flag_type=FlagType.PROMPT_INJECTION,
            status=FlagStatus.OPEN,
            defaults={
                "user": attempt.user,
                "details_json": {"patterns_matched": hits},
            },
        )

    return PrecheckReport(
        word_count=word_count,
        empty_sections=empty_sections,
        cited_paths_valid=len(invalid_paths) == 0,
        invalid_paths=invalid_paths,
        injection_hits=hits,
    )
