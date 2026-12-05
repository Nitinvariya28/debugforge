"""Dynamic L1-L10 case generation, validation, deduplication, and reserve-pool fallback."""

from __future__ import annotations

import json

from django.db import transaction

from apps.adminops.models import OutboxOp, VectorOutbox
from apps.catalog.models import Track
from apps.curriculum.models import Level
from apps.llm.contracts import GeneratedCase, ValidationResult
from apps.llm.exceptions import LlmInvocationError, LlmSchemaError
from apps.llm.gateway import LlmGateway, get_llm_gateway
from apps.llm.prompts import render_prompt
from apps.llmcases.models import LlmCase, LlmCaseStatus, ServedCase
from apps.projectbank.models import FindingOwnerType, LargeProject, ReferenceFinding
from apps.vectorstore.services import is_semantically_duplicate_case


def _evidence_lines_valid(case: GeneratedCase) -> bool:
    """Verify every expected_finding references an existing evidence path and valid line span."""
    line_counts = {ev.path: len(ev.content.splitlines()) for ev in case.evidence}
    for ef in case.expected_findings:
        max_lines = line_counts.get(ef.evidence_ref.path)
        if not max_lines:
            return False
        s, e = ef.evidence_ref.lines
        if not (1 <= s <= e <= max_lines):
            return False
    return True


def _is_duplicate_fingerprint(user, track: Track, level: Level, case: GeneratedCase) -> bool:
    fp = case.fingerprint.model_dump()
    seen_ids = ServedCase.objects.filter(user=user).values_list("llm_case_id", flat=True)
    user_fps = LlmCase.objects.filter(id__in=seen_ids, track=track, level=level).values_list(
        "fingerprint_json", flat=True
    )
    if fp in user_fps:
        return True
    recent_fps = LlmCase.objects.filter(track=track, level=level).order_by("-created_at")[:200].values_list(
        "fingerprint_json", flat=True
    )
    return fp in recent_fps


@transaction.atomic
def _persist_generated_case(
    *,
    track: Track,
    level: Level,
    case: GeneratedCase,
    gen_model: str,
    validation: ValidationResult,
    status_value: str = LlmCaseStatus.ACTIVE,
) -> LlmCase:
    llm_case = LlmCase.objects.create(
        track=track,
        level=level,
        scenario_md=case.scenario,
        learner_task_md=case.learner_task,
        evidence_json=[ev.model_dump() for ev in case.evidence],
        reference_solution_md=case.reference_solution,
        fingerprint_json=case.fingerprint.model_dump(),
        status=status_value,
        generator_model=gen_model,
        validator_json=validation.model_dump(),
        prompt_version="v1",
    )

    for ef in case.expected_findings:
        rf = ReferenceFinding.objects.create(
            owner_type=FindingOwnerType.LLM_CASE,
            project=None,
            llm_case=llm_case,
            finding_key=ef.key,
            brief_levels_json=[level.number],
            track_scope_json=[track.slug],
            title=ef.title,
            category=ef.category,
            severity=ef.severity,
            weight=ef.weight,
            evidence_json={"path": ef.evidence_ref.path, "start_line": ef.evidence_ref.lines[0], "end_line": ef.evidence_ref.lines[1]},
            root_cause_md=ef.root_cause,
            accepted_fixes_md="\n".join(ef.accepted_fixes),
        )
        VectorOutbox.objects.create(
            collection="reference_findings",
            entity_type="ReferenceFinding",
            entity_id=str(rf.id),
            op=OutboxOp.UPSERT,
            payload_json={"finding_key": rf.finding_key, "track": track.slug},
        )

    VectorOutbox.objects.create(
        collection="case_questions",
        entity_type="LlmCase",
        entity_id=str(llm_case.id),
        op=OutboxOp.UPSERT,
        payload_json={"track_id": track.id, "level": level.number, "fingerprint": llm_case.fingerprint_json},
    )
    VectorOutbox.objects.create(
        collection="case_solutions",
        entity_type="LlmCase",
        entity_id=str(llm_case.id),
        op=OutboxOp.UPSERT,
        payload_json={"track_id": track.id, "level": level.number},
    )
    return llm_case


def acquire_case_for_attempt(
    *,
    user,
    track: Track,
    level: Level,
    gateway: LlmGateway | None = None,
) -> LlmCase | None:
    """Return unseen ACTIVE case, or run up to 3 HF generate/validate/dedupe loops -> RESERVE fallback."""
    seen_ids = set(ServedCase.objects.filter(user=user).values_list("llm_case_id", flat=True))
    existing_active = (
        LlmCase.objects.filter(track=track, level=level, status=LlmCaseStatus.ACTIVE)
        .exclude(id__in=seen_ids)
        .order_by("created_at")
        .first()
    )
    if existing_active is not None:
        return existing_active

    gw = gateway if gateway is not None else get_llm_gateway()
    if gw is not None:
        avoid_fps = list(
            LlmCase.objects.filter(track=track, level=level)
            .order_by("-created_at")[:10]
            .values_list("fingerprint_json", flat=True)
        )
        for _ in range(2):
            try:
                gen_prompt = render_prompt(
                    "generator",
                    version="v1",
                    track_slug=track.slug,
                    track_name=track.name,
                    level_number=level.number,
                    stage=level.stage,
                    objective=level.objective,
                    allowed_categories=", ".join(level.allowed_categories_json or []),
                    avoid_fingerprints=json.dumps(avoid_fps),
                )
                gen_res = gw.call_structured(
                    purpose="GENERATOR",
                    prompt=gen_prompt,
                    response_model=GeneratedCase,
                    system_instruction="Author realistic static debugging cases. Never execute code or expose secrets.",
                    max_retries=1,
                )
                candidate: GeneratedCase = gen_res.parsed  # type: ignore[assignment]
                if not _evidence_lines_valid(candidate):
                    continue
                if _is_duplicate_fingerprint(user, track, level, candidate) or is_semantically_duplicate_case(
                    user=user, track=track, level=level, candidate=candidate, gateway=gw
                ):
                    avoid_fps.append(candidate.fingerprint.model_dump())
                    continue

                val_prompt = render_prompt(
                    "validator",
                    version="v1",
                    level_number=level.number,
                    stage=level.stage,
                    candidate_json=candidate.model_dump_json(),
                )
                val_res = gw.call_structured(
                    purpose="VALIDATOR",
                    prompt=val_prompt,
                    response_model=ValidationResult,
                    system_instruction="Strictly audit static evidence grounding, difficulty, and secret safety.",
                    max_retries=1,
                )
                validation: ValidationResult = val_res.parsed  # type: ignore[assignment]
                if (
                    validation.is_valid
                    and validation.evidence_grounded
                    and validation.difficulty_appropriate
                    and validation.no_secrets_or_pii
                ):
                    return _persist_generated_case(
                        track=track,
                        level=level,
                        case=candidate,
                        gen_model=gen_res.model,
                        validation=validation,
                    )
            except (LlmInvocationError, LlmSchemaError):
                continue

    return (
        LlmCase.objects.filter(track=track, level=level, status=LlmCaseStatus.RESERVE)
        .exclude(id__in=seen_ids)
        .order_by("created_at")
        .first()
    )


# Avoid unused import warnings for LargeProject if inspected
_ = LargeProject
