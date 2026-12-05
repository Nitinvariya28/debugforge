"""Attempt lifecycle, draft, upload, ZIP download, hint, and submission API views."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
import hashlib
import json
import math

from django.db import IntegrityError, transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import TimeAccommodation
from apps.adminops.models import FlagStatus, FlagType, IntegrityFlag
from apps.attempts.models import (
    Attempt,
    AttemptCaseKind,
    AttemptStatus,
    DownloadEvent,
    HintUsage,
    ReportDraft,
    Submission,
    SubmitReason,
)
from apps.attempts.serializers import (
    DraftSaveSerializer,
    HintRequestSerializer,
    StartAttemptSerializer,
    SubmitAttemptSerializer,
)
from apps.attempts.timer import enforce_if_expired
from apps.attempts.upload_parser import store_and_parse_upload
from apps.catalog.models import Track
from apps.common.exceptions import ApiDomainError
from apps.common.permissions import IsAttemptOwner
from apps.common.throttles import AttemptStartThrottle, DownloadThrottle, DraftSaveThrottle
from apps.curriculum.models import CaseSource, Level
from apps.evaluation.judge_pipeline import evaluate_submission, mark_attempt_eval_error
from apps.evaluation.prechecks import count_report_words
from apps.llm.contracts import HintOutput
from apps.llm.exceptions import LlmInvocationError, LlmSchemaError
from apps.llm.gateway import get_llm_gateway
from apps.llm.prompts import render_prompt
from apps.llmcases.models import ServedCase
from apps.llmcases.services import acquire_case_for_attempt
from apps.progression.models import LevelProgress, ProgressState
from apps.progression.rules_engine import can_start_attempt
from apps.progression.services import (
    build_attempt_rule_snapshot,
    load_rule_settings,
    pick_unseen_project,
)
from apps.projectbank.models import ProjectAssignment, ProjectBrief
from apps.projectbank.zip_builder import build_attempt_zip_bytes


def _active_multiplier(user, now) -> Decimal:
    accomm = (
        TimeAccommodation.objects.filter(user=user, is_active=True)
        .order_by("-created_at")
        .first()
    )
    if accomm and (accomm.expires_at is None or accomm.expires_at > now):
        return accomm.multiplier
    return Decimal("1.00")


def _get_owned_attempt(request, attempt_id) -> Attempt:
    enforce_if_expired(attempt_id)
    attempt = get_object_or_404(
        Attempt.objects.select_related(
            "track",
            "level",
            "level__rubric",
            "llm_case",
            "assignment",
            "assignment__project",
        ),
        pk=attempt_id,
    )
    perm = IsAttemptOwner()
    if not perm.has_object_permission(request, None, attempt):
        raise ApiDomainError(
            code="PERMISSION_DENIED",
            message="You do not have permission to access this attempt.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return attempt


class AttemptStartView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [AttemptStartThrottle]

    @extend_schema(request=StartAttemptSerializer, responses={201: OpenApiTypes.OBJECT})
    @transaction.atomic
    def post(self, request):
        serializer = StartAttemptSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        track = get_object_or_404(Track, slug=serializer.validated_data["track"], is_active=True)
        level = get_object_or_404(
            Level.objects.select_related("rubric"),
            track=track,
            number=serializer.validated_data["level_number"],
        )
        now = timezone.now()
        rules = load_rule_settings()

        snapshot = build_attempt_rule_snapshot(request.user, track, level, now)
        decision = can_start_attempt(snapshot, rules, now)
        if not decision.allowed:
            if decision.error_code == "POOL_EXHAUSTED" and level.case_source == CaseSource.PROJECT_BANK:
                lp, _ = LevelProgress.objects.select_for_update().get_or_create(
                    user=request.user,
                    track=track,
                    level=level,
                    defaults={"state": ProgressState.AVAILABLE},
                )
                lp.locked_until = now + timedelta(days=rules.pool_exhaustion_lock_days)
                lp.save(update_fields=["locked_until", "updated_at"])
            raise ApiDomainError(
                code=decision.error_code or "ATTEMPT_DENIED",
                message=decision.message,
                status_code=decision.http_status,
                details=decision.details,
            )

        multiplier = _active_multiplier(request.user, now)
        scaled_seconds = math.ceil(level.time_limit_seconds * float(multiplier))

        llm_case = None
        assignment = None
        if level.case_source == CaseSource.LLM:
            case_kind = AttemptCaseKind.LLM_CASE
            llm_case = acquire_case_for_attempt(user=request.user, track=track, level=level)
            if llm_case is None:
                raise ApiDomainError(
                    code="CASE_GENERATION_UNAVAILABLE",
                    message="No unseen LLM case is currently available for this level.",
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                )
        else:
            case_kind = (
                AttemptCaseKind.MASTER_PROJECT
                if level.case_source == CaseSource.MASTER_PROJECT
                else AttemptCaseKind.PROJECT_BANK
            )
            proj, cycle_no = pick_unseen_project(request.user, track, level)
            if proj is None:
                raise ApiDomainError(
                    code="POOL_EXHAUSTED",
                    message="No eligible unseen project found.",
                    status_code=status.HTTP_423_LOCKED,
                )
            assignment = ProjectAssignment.objects.create(
                user=request.user,
                project=proj,
                brief_level=level.number,
                cycle_no=cycle_no,
            )
            brief = ProjectBrief.objects.filter(project=proj, level_number=level.number).first()
            if brief and brief.time_limit_override_seconds:
                scaled_seconds = math.ceil(brief.time_limit_override_seconds * float(multiplier))

        last_attempt_no = (
            Attempt.objects.filter(user=request.user, track=track, level=level)
            .order_by("-attempt_no")
            .values_list("attempt_no", flat=True)
            .first()
            or 0
        )

        lock_key = f"{request.user.id}:{track.id}"
        deadline = now + timedelta(seconds=scaled_seconds)
        try:
            attempt = Attempt.objects.create(
                user=request.user,
                track=track,
                level=level,
                attempt_no=last_attempt_no + 1,
                case_kind=case_kind,
                llm_case=llm_case,
                assignment=assignment,
                status=AttemptStatus.ACTIVE,
                active_lock_key=lock_key,
                started_at=now,
                deadline_at=deadline,
                time_limit_seconds=scaled_seconds,
                multiplier_applied=multiplier,
            )
        except IntegrityError as exc:
            raise ApiDomainError(
                code="ACTIVE_ATTEMPT_EXISTS",
                message="Another active attempt already exists in this track.",
                status_code=status.HTTP_409_CONFLICT,
            ) from exc

        if llm_case is not None:
            ServedCase.objects.create(
                user=request.user,
                llm_case=llm_case,
                first_attempt_id=attempt.id,
            )

        ReportDraft.objects.create(
            attempt=attempt,
            content_json={"case_summary": "", "findings": [], "finding_chains": []},
            word_count=0,
            version=1,
        )

        lp, _ = LevelProgress.objects.select_for_update().get_or_create(
            user=request.user,
            track=track,
            level=level,
            defaults={"state": ProgressState.IN_PROGRESS},
        )
        if lp.state in (ProgressState.LOCKED, ProgressState.AVAILABLE):
            lp.state = ProgressState.IN_PROGRESS
            lp.save(update_fields=["state", "updated_at"])

        return Response(
            {
                "id": str(attempt.id),
                "track": track.slug,
                "level_number": level.number,
                "case_kind": attempt.case_kind,
                "status": attempt.status,
                "server_now": now.isoformat(),
                "started_at": attempt.started_at.isoformat(),
                "deadline_at": attempt.deadline_at.isoformat(),
                "time_limit_seconds": attempt.time_limit_seconds,
                "multiplier_applied": f"{attempt.multiplier_applied:.2f}",
            },
            status=status.HTTP_201_CREATED,
        )


class AttemptDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request, attempt_id):
        attempt = _get_owned_attempt(request, attempt_id)
        now = timezone.now()
        rules = load_rule_settings()
        rubric = attempt.level.rubric

        case_payload = None
        if attempt.llm_case:
            # Strict Reference Isolation: NEVER return reference_solution_md or fingerprint_json here
            case_payload = {
                "title": attempt.level.title,
                "scenario_md": attempt.llm_case.scenario_md,
                "learner_task_md": attempt.llm_case.learner_task_md,
                "evidence": attempt.llm_case.evidence_json,
            }

        brief_payload = None
        if attempt.assignment_id:
            proj = attempt.assignment.project
            brief = ProjectBrief.objects.filter(
                project=proj, level_number=attempt.assignment.brief_level
            ).first()
            brief_payload = {
                "project_code": proj.code,
                "title": proj.title,
                "brief_md": brief.brief_md if brief else "",
                "manifest_paths": sorted((proj.manifest_json or {}).keys())[:100],
            }

        draft = getattr(attempt, "draft", None)
        hints = [
            {
                "hint_number": h.hint_number,
                "prompt_question": h.prompt_question,
                "hint_text": h.hint_text,
                "xp_penalty_pct": h.xp_penalty_pct,
            }
            for h in attempt.hints.order_by("hint_number")
        ]

        return Response(
            {
                "id": str(attempt.id),
                "track": attempt.track.slug,
                "level_number": attempt.level.number,
                "case_kind": attempt.case_kind,
                "status": attempt.status,
                "server_now": now.isoformat(),
                "started_at": attempt.started_at.isoformat() if attempt.started_at else None,
                "deadline_at": attempt.deadline_at.isoformat() if attempt.deadline_at else None,
                "grace_seconds": rules.grace_seconds,
                "case": case_payload,
                "project_brief": brief_payload,
                "draft": {
                    "version": draft.version if draft else 1,
                    "word_count": draft.word_count if draft else 0,
                    "content_json": draft.content_json if draft else {},
                },
                "hints_used": hints,
                "limits": {
                    "max_words": rubric.max_words,
                    "max_finding_blocks": rubric.max_finding_blocks,
                    "hints_allowed": 2 if attempt.case_kind == AttemptCaseKind.LLM_CASE else 0,
                },
            }
        )


class AttemptDraftView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [DraftSaveThrottle]

    @extend_schema(request=DraftSaveSerializer, responses={200: OpenApiTypes.OBJECT})
    @transaction.atomic
    def put(self, request, attempt_id):
        attempt = _get_owned_attempt(request, attempt_id)
        if attempt.status not in (AttemptStatus.ACTIVE, AttemptStatus.EVAL_ERROR):
            raise ApiDomainError(
                code="ATTEMPT_CLOSED",
                message="Attempt is no longer open for editing.",
                status_code=status.HTTP_423_LOCKED,
            )

        serializer = DraftSaveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        content = serializer.validated_data["content_json"]
        client_version = serializer.validated_data["version"]

        rubric = attempt.level.rubric
        word_count = count_report_words(content)
        findings = content.get("findings") or []
        if word_count > rubric.max_words:
            raise ApiDomainError(
                code="WORD_CAP_EXCEEDED",
                message=f"Draft exceeds word limit ({word_count} > {rubric.max_words}).",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        if len(findings) > rubric.max_finding_blocks:
            raise ApiDomainError(
                code="FINDING_BLOCK_CAP_EXCEEDED",
                message=f"Findings exceed limit ({len(findings)} > {rubric.max_finding_blocks}).",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        draft = ReportDraft.objects.select_for_update().get(attempt=attempt)
        if draft.version != client_version:
            raise ApiDomainError(
                code="VERSION_CONFLICT",
                message="Draft has a newer version on server.",
                status_code=status.HTTP_409_CONFLICT,
                details={"current_version": draft.version},
            )

        draft.content_json = content
        draft.word_count = word_count
        draft.version += 1
        draft.save()
        return Response(
            {
                "version": draft.version,
                "word_count": draft.word_count,
                "saved_at": draft.saved_at.isoformat(),
            }
        )


class AttemptSubmitView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(request=SubmitAttemptSerializer, responses={200: OpenApiTypes.OBJECT})
    def post(self, request, attempt_id):
        attempt = _get_owned_attempt(request, attempt_id)
        if attempt.status not in (AttemptStatus.ACTIVE, AttemptStatus.EVAL_ERROR):
            raise ApiDomainError(
                code="ALREADY_SUBMITTED",
                message="Attempt has already been submitted or closed.",
                status_code=status.HTTP_409_CONFLICT,
            )

        serializer = SubmitAttemptSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        content = serializer.validated_data["content_json"]

        if not str(content.get("case_summary") or "").strip():
            raise ApiDomainError(
                code="MISSING_REQUIRED_SECTIONS",
                message="Case summary is required before submission.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        rubric = attempt.level.rubric
        word_count = count_report_words(content)
        if word_count > rubric.max_words:
            raise ApiDomainError(
                code="WORD_CAP_EXCEEDED",
                message=f"Submission exceeds word cap ({word_count} > {rubric.max_words}).",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        now = timezone.now()
        reason = (
            SubmitReason.MANUAL
            if (attempt.deadline_at is None or now <= attempt.deadline_at)
            else SubmitReason.GRACE
        )

        with transaction.atomic():
            locked = Attempt.objects.select_for_update().get(pk=attempt.pk)
            if locked.status not in (AttemptStatus.ACTIVE, AttemptStatus.EVAL_ERROR):
                raise ApiDomainError(
                    code="ALREADY_SUBMITTED",
                    message="Attempt has already been submitted or closed.",
                    status_code=status.HTTP_409_CONFLICT,
                )
            sub, _ = Submission.objects.update_or_create(
                attempt=attempt,
                defaults={
                    "source": serializer.validated_data["source"],
                    "content_json": content,
                    "upload_key": serializer.validated_data.get("upload_key"),
                    "word_count": word_count,
                    "submitted_at": now,
                },
            )
            attempt.status = AttemptStatus.SUBMITTED
            attempt.counted = True
            attempt.submitted_at = now
            attempt.submit_reason = reason
            attempt.active_lock_key = None
            attempt.save(update_fields=["status", "counted", "submitted_at", "submit_reason", "active_lock_key"])

        try:
            evaluate_submission(attempt, sub)
        except (LlmInvocationError, LlmSchemaError) as exc:
            mark_attempt_eval_error(attempt.id)
            raise ApiDomainError(
                code="EVALUATION_FAILED_NO_PENALTY",
                message="Automated evaluation failed due to upstream LLM unavailability; no penalty applied.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            ) from exc

        return Response(
            {
                "attempt_id": str(attempt.id),
                "status": attempt.status,
                "submit_reason": reason,
                "submitted_at": now.isoformat(),
                "result_url": f"/api/v1/attempts/{attempt.id}/result",
            },
            status=status.HTTP_200_OK,
        )


class AttemptUploadView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [MultiPartParser]

    @extend_schema(request=OpenApiTypes.BINARY, responses={200: OpenApiTypes.OBJECT})
    def post(self, request, attempt_id):
        attempt = _get_owned_attempt(request, attempt_id)
        if attempt.status not in (AttemptStatus.ACTIVE, AttemptStatus.EVAL_ERROR):
            raise ApiDomainError(
                code="ATTEMPT_CLOSED",
                message="Cannot upload to a closed attempt.",
                status_code=status.HTTP_423_LOCKED,
            )
        uploaded_file = request.FILES.get("file")
        if uploaded_file is None:
            raise ApiDomainError(
                code="VALIDATION_ERROR",
                message="Multipart field `file` is required.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        parsed = store_and_parse_upload(str(attempt.id), uploaded_file)
        return Response(parsed, status=status.HTTP_200_OK)


class AttemptDownloadView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [DownloadThrottle]

    @extend_schema(responses={200: OpenApiTypes.BINARY})
    @transaction.atomic
    def get(self, request, attempt_id):
        attempt = _get_owned_attempt(request, attempt_id)
        if attempt.status != AttemptStatus.ACTIVE:
            raise ApiDomainError(
                code="ATTEMPT_CLOSED",
                message="Attempt is no longer active for download.",
                status_code=status.HTTP_423_LOCKED,
            )
        if attempt.assignment_id is None:
            raise ApiDomainError(
                code="NOT_PROJECT_ATTEMPT",
                message="ZIP downloads apply only to Level 11-15 project attempts.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        proj = attempt.assignment.project
        brief = get_object_or_404(
            ProjectBrief, project=proj, level_number=attempt.assignment.brief_level
        )
        zip_bytes, watermark_hash = build_attempt_zip_bytes(attempt, proj, brief)

        now = timezone.now()
        if attempt.first_download_at is None:
            attempt.first_download_at = now
            attempt.save(update_fields=["first_download_at"])

        ip_raw = request.META.get("REMOTE_ADDR", "")
        ip_hash = hashlib.sha256(ip_raw.encode("utf-8")).hexdigest() if ip_raw else ""
        DownloadEvent.objects.create(
            attempt=attempt,
            user=request.user,
            watermark_hash=watermark_hash,
            ip_hash=ip_hash,
        )

        attempt_downloads = DownloadEvent.objects.filter(attempt=attempt)
        distinct_ips = {
            h for h in attempt_downloads.values_list("ip_hash", flat=True) if h
        }
        total_downloads = attempt_downloads.count()
        if len(distinct_ips) >= 2 or total_downloads >= 4:
            IntegrityFlag.objects.update_or_create(
                attempt=attempt,
                flag_type=FlagType.DOWNLOAD_ANOMALY,
                status=FlagStatus.OPEN,
                defaults={
                    "user": request.user,
                    "details_json": {
                        "distinct_ip_hashes": len(distinct_ips),
                        "total_downloads": total_downloads,
                    },
                },
            )

        filename = f"{proj.code}_v{proj.version}_L{brief.level_number}_attempt.zip"
        resp = HttpResponse(zip_bytes, content_type="application/zip")
        resp["Content-Disposition"] = f'attachment; filename="{filename}"'
        return resp


class AttemptHintView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(request=HintRequestSerializer, responses={201: OpenApiTypes.OBJECT})
    @transaction.atomic
    def post(self, request, attempt_id):
        attempt = _get_owned_attempt(request, attempt_id)
        if attempt.status != AttemptStatus.ACTIVE:
            raise ApiDomainError(
                code="ATTEMPT_CLOSED",
                message="Cannot request hints on a closed attempt.",
                status_code=status.HTTP_423_LOCKED,
            )
        if attempt.case_kind != AttemptCaseKind.LLM_CASE or attempt.level.number > 10:
            raise ApiDomainError(
                code="HINTS_NOT_ALLOWED_ON_L11_PLUS",
                message="Hints are available only on Levels 1-10.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        existing = attempt.hints.count()
        if existing >= 2:
            raise ApiDomainError(
                code="HINT_LIMIT_REACHED",
                message="Maximum of 2 hints per attempt reached.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        serializer = HintRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        question = serializer.validated_data["question"].strip()

        # HintWriter sees ONLY case evidence/scenario (never reference_solution_md!)
        evidence = attempt.llm_case.evidence_json if attempt.llm_case else []
        first_path = evidence[0].get("path", "supplied source files") if evidence else "supplied source files"
        hint_text = (
            f"Focus on error handling, input boundaries, and DB/state transitions inside `{first_path}` "
            f"related to: {question[:120]}"
        )
        gw = get_llm_gateway()
        if gw is not None and attempt.llm_case is not None:
            try:
                hint_prompt = render_prompt(
                    "hint_writer",
                    version="v1",
                    level_number=attempt.level.number,
                    track_slug=attempt.track.slug,
                    scenario_md=attempt.llm_case.scenario_md,
                    evidence_json=json.dumps(evidence, ensure_ascii=False),
                    question=question,
                )
                hint_res = gw.call_structured(
                    purpose="HINT",
                    prompt=hint_prompt,
                    response_model=HintOutput,
                    system_instruction="Provide one concise directional debugging hint without giving away the answer.",
                    attempt=attempt,
                )
                hint_text = hint_res.parsed.hint_text  # type: ignore[union-attr]
            except (LlmInvocationError, LlmSchemaError):
                pass

        hint_num = existing + 1
        HintUsage.objects.create(
            attempt=attempt,
            hint_number=hint_num,
            prompt_question=question,
            hint_text=hint_text,
            xp_penalty_pct=10,
        )
        return Response(
            {
                "hint_number": hint_num,
                "hints_remaining": 2 - hint_num,
                "xp_penalty_pct": 10,
                "hint_text": hint_text,
            },
            status=status.HTTP_201_CREATED,
        )
