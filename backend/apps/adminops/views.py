"""Dispute submission, admin/reviewer dispute resolution, integrity review, voiding, and accommodations."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Count, F, Q, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Profile, TimeAccommodation, User, UserRole
from apps.adminops.consistency import audit_database_issues, reconcile_database_consistency
from apps.adminops.models import (
    AuditLog,
    Dispute,
    DisputeStatus,
    FlagStatus,
    IntegrityFlag,
    LlmCallLog,
    LlmCallStatus,
    OutboxStatus,
    VectorOutbox,
)
from apps.attempts.models import Attempt, AttemptStatus
from apps.catalog.models import Track
from apps.common.exceptions import ApiDomainError
from apps.common.pagination import StandardPagination
from apps.common.permissions import IsAdminRole, IsReviewerOrAdmin
from apps.curriculum.models import Level
from apps.evaluation.judge_pipeline import _load_scoring_config
from apps.evaluation.models import Evaluation, EvaluationStatus, FindingMatch
from apps.evaluation.scoring import FindingSpec, JudgeOutputData, score_report
from apps.llmcases.models import LlmCase, LlmCaseStatus
from apps.progression.models import LevelProgress, ProgressState, XpLedger, XpReason
from apps.progression.services import apply_evaluation_progression
from apps.projectbank.models import LargeProject, ProjectStatus


def _void_attempt_tx(attempt: Attempt, actor: User, reason: str) -> None:
    prev_status = attempt.status
    attempt.status = AttemptStatus.VOIDED
    attempt.counted = False
    attempt.active_lock_key = None
    attempt.save(update_fields=["status", "counted", "active_lock_key"])

    awarded = sum(
        XpLedger.objects.filter(user=attempt.user, attempt=attempt).values_list("amount", flat=True)
    )
    if awarded > 0:
        XpLedger.objects.create(
            user=attempt.user,
            attempt=attempt,
            amount=-awarded,
            reason=XpReason.VOID_REVERSAL,
        )
        Profile.objects.filter(user=attempt.user).update(total_xp=F("total_xp") - awarded)

    lp = LevelProgress.objects.filter(
        user=attempt.user, track=attempt.track, level=attempt.level
    ).first()
    if lp:
        lp.locked_until = None
        if lp.state == ProgressState.IN_PROGRESS:
            lp.state = ProgressState.AVAILABLE
        lp.save(update_fields=["locked_until", "state", "updated_at"])

    AuditLog.objects.create(
        actor=actor,
        action="VOID_ATTEMPT",
        target_type="Attempt",
        target_id=str(attempt.id),
        before_json={"status": prev_status},
        after_json={"status": AttemptStatus.VOIDED, "reason": reason, "xp_reversed": awarded},
    )


class EvaluationDisputeCreateView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(request=OpenApiTypes.OBJECT, responses={201: OpenApiTypes.OBJECT})
    @transaction.atomic
    def post(self, request, evaluation_id: int):
        evaluation = get_object_or_404(
            Evaluation.objects.select_related("submission__attempt"),
            pk=evaluation_id,
        )
        attempt = evaluation.submission.attempt
        if attempt.user_id != request.user.id:
            raise ApiDomainError(
                code="PERMISSION_DENIED",
                message="You can only dispute your own evaluation.",
                status_code=status.HTTP_403_FORBIDDEN,
            )

        if (timezone.now() - evaluation.evaluated_at) > timedelta(days=7):
            raise ApiDomainError(
                code="DISPUTE_WINDOW_EXPIRED",
                message="Disputes must be submitted within 7 days of evaluation.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        if Dispute.objects.filter(evaluation=evaluation).exists():
            raise ApiDomainError(
                code="DISPUTE_ALREADY_EXISTS",
                message="A dispute has already been filed for this evaluation.",
                status_code=status.HTTP_409_CONFLICT,
            )

        reason_md = str(request.data.get("reason_md") or "").strip()
        if not reason_md:
            raise ApiDomainError(
                code="VALIDATION_ERROR",
                message="reason_md is required.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        dispute = Dispute.objects.create(
            evaluation=evaluation,
            raised_by=request.user,
            reason_md=reason_md,
            status=DisputeStatus.OPEN,
        )
        return Response(
            {
                "id": dispute.id,
                "evaluation_id": evaluation.id,
                "status": dispute.status,
                "created_at": dispute.created_at.isoformat(),
            },
            status=status.HTTP_201_CREATED,
        )


class AdminDisputeListView(APIView):
    permission_classes = [IsReviewerOrAdmin]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        qs = Dispute.objects.all().select_related(
            "evaluation",
            "evaluation__submission",
            "evaluation__submission__attempt",
            "raised_by",
        ).order_by("-created_at")
        status_filter = request.query_params.get("status")
        if status_filter:
            qs = qs.filter(status=status_filter)

        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        data = [
            {
                "id": d.id,
                "evaluation_id": d.evaluation_id,
                "attempt_id": str(d.evaluation.submission.attempt_id),
                "raised_by": d.raised_by.email,
                "reason_md": d.reason_md,
                "status": d.status,
                "total_score": f"{d.evaluation.total_score:.1f}",
                "passed": d.evaluation.passed,
                "created_at": d.created_at.isoformat(),
            }
            for d in page
        ]
        return paginator.get_paginated_response(data)


class AdminDisputeResolveView(APIView):
    permission_classes = [IsReviewerOrAdmin]

    @extend_schema(request=OpenApiTypes.OBJECT, responses={200: OpenApiTypes.OBJECT})
    @transaction.atomic
    def post(self, request, dispute_id: int):
        dispute = get_object_or_404(
            Dispute.objects.select_related(
                "evaluation",
                "evaluation__rubric",
                "evaluation__submission__attempt",
                "evaluation__submission__attempt__level",
                "evaluation__submission__attempt__track",
            ),
            pk=dispute_id,
        )
        decision = request.data.get("decision")
        if decision not in (
            DisputeStatus.UPHELD,
            DisputeStatus.OVERRIDDEN,
            DisputeStatus.VOIDED,
            DisputeStatus.REJECTED,
        ):
            raise ApiDomainError(
                code="VALIDATION_ERROR",
                message="Invalid dispute decision.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        ev = dispute.evaluation
        attempt = ev.submission.attempt
        notes = str(request.data.get("resolution_notes") or "").strip()
        prev_score = str(ev.total_score)

        if decision == DisputeStatus.OVERRIDDEN:
            adj_credits = request.data.get("adjusted_finding_credits") or {}
            adj_criteria = request.data.get("adjusted_criteria") or {}

            matches = list(FindingMatch.objects.filter(evaluation=ev).select_related("reference_finding"))
            credits_map: dict[str, float] = {}
            specs: list[FindingSpec] = []
            for m in matches:
                key = m.reference_finding.finding_key
                val = float(adj_credits.get(key, m.credit))
                credits_map[key] = val
                specs.append(FindingSpec(key, m.reference_finding.severity, m.reference_finding.category))
                if key in adj_credits:
                    m.credit = Decimal(str(val))
                    m.save(update_fields=["credit"])

            run0 = ev.runs.order_by("run_no").first()
            base_criteria = dict((run0.raw_json or {}).get("criteria") or {}) if run0 else {}
            for k, v in adj_criteria.items():
                base_criteria[k] = int(v)

            rubric_weights = {k: float(v) for k, v in (ev.rubric.weights_json or {}).items()}
            judge_out = JudgeOutputData(
                finding_credits=credits_map,
                criteria_anchors={k: int(v) for k, v in base_criteria.items()},
                false_positives=list((ev.feedback_json or {}).get("false_positives") or []),
            )
            res = score_report(judge_out, rubric_weights, specs, _load_scoring_config(attempt))

            ev.criteria_json = res.marks
            ev.total_score = Decimal(str(res.total))
            ev.passed = res.passed
            ev.gate_applied = res.gate_applied
            ev.status = EvaluationStatus.OVERRIDDEN
            ev.save(update_fields=["criteria_json", "total_score", "passed", "gate_applied", "status"])

            apply_evaluation_progression(
                attempt=attempt,
                total_score=ev.total_score,
                passed=ev.passed,
                now_utc=timezone.now(),
            )
        elif decision == DisputeStatus.VOIDED:
            _void_attempt_tx(attempt, request.user, notes or "Dispute resolved as VOIDED")

        dispute.status = decision
        dispute.resolved_by = request.user
        dispute.resolution_notes = notes
        dispute.resolved_at = timezone.now()
        dispute.save(update_fields=["status", "resolved_by", "resolution_notes", "resolved_at"])

        AuditLog.objects.create(
            actor=request.user,
            action="RESOLVE_DISPUTE",
            target_type="Dispute",
            target_id=str(dispute.id),
            before_json={"total_score": prev_score},
            after_json={"decision": decision, "new_total_score": f"{ev.total_score:.1f}", "passed": ev.passed},
        )
        return Response(
            {
                "id": dispute.id,
                "status": dispute.status,
                "new_total_score": f"{ev.total_score:.1f}",
                "passed": ev.passed,
            }
        )


class AdminIntegrityFlagListView(APIView):
    permission_classes = [IsReviewerOrAdmin]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        qs = IntegrityFlag.objects.all().select_related("attempt", "user").order_by("-created_at")
        flag_status = request.query_params.get("status")
        flag_type = request.query_params.get("flag_type")
        if flag_status:
            qs = qs.filter(status=flag_status)
        if flag_type:
            qs = qs.filter(flag_type=flag_type)

        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        data = [
            {
                "id": f.id,
                "attempt_id": str(f.attempt_id),
                "user": f.user.email,
                "flag_type": f.flag_type,
                "similarity_score": str(f.similarity_score) if f.similarity_score else None,
                "details_json": f.details_json,
                "status": f.status,
                "created_at": f.created_at.isoformat(),
            }
            for f in page
        ]
        return paginator.get_paginated_response(data)


class AdminIntegrityFlagReviewView(APIView):
    permission_classes = [IsReviewerOrAdmin]

    @extend_schema(request=OpenApiTypes.OBJECT, responses={200: OpenApiTypes.OBJECT})
    def post(self, request, flag_id: int):
        flag = get_object_or_404(IntegrityFlag, pk=flag_id)
        target = request.data.get("status")
        if target not in (FlagStatus.CLEARED, FlagStatus.CONFIRMED):
            raise ApiDomainError(
                code="VALIDATION_ERROR",
                message="status must be CLEARED or CONFIRMED.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        prev = flag.status
        flag.status = target
        flag.reviewed_by = request.user
        flag.reviewed_at = timezone.now()
        flag.save(update_fields=["status", "reviewed_by", "reviewed_at"])
        AuditLog.objects.create(
            actor=request.user,
            action="REVIEW_INTEGRITY_FLAG",
            target_type="IntegrityFlag",
            target_id=str(flag.id),
            before_json={"status": prev},
            after_json={"status": target, "notes": str(request.data.get("notes") or "")},
        )
        return Response({"id": flag.id, "status": flag.status})


class AdminVoidAttemptView(APIView):
    permission_classes = [IsAdminRole]

    @extend_schema(request=OpenApiTypes.OBJECT, responses={200: OpenApiTypes.OBJECT})
    @transaction.atomic
    def post(self, request, attempt_id):
        attempt = get_object_or_404(Attempt, pk=attempt_id)
        reason = str(request.data.get("reason") or "Admin voided attempt").strip()
        _void_attempt_tx(attempt, request.user, reason)
        return Response({"attempt_id": str(attempt.id), "status": attempt.status, "counted": attempt.counted})


class AdminUserAccommodationView(APIView):
    permission_classes = [IsAdminRole]

    @extend_schema(request=OpenApiTypes.OBJECT, responses={201: OpenApiTypes.OBJECT})
    @transaction.atomic
    def post(self, request, user_id: int):
        target_user = get_object_or_404(User, pk=user_id)
        raw_mult = str(request.data.get("multiplier", "1.00"))
        if raw_mult not in {"1.00", "1.25", "1.50", "2.00"}:
            raise ApiDomainError(
                code="VALIDATION_ERROR",
                message="multiplier must be one of 1.00, 1.25, 1.50, 2.00.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        reason = str(request.data.get("reason") or "").strip() or "Admin accommodation grant"
        is_active = bool(request.data.get("is_active", True))

        if is_active:
            TimeAccommodation.objects.filter(user=target_user, is_active=True).update(is_active=False)

        accomm = TimeAccommodation.objects.create(
            user=target_user,
            multiplier=Decimal(raw_mult),
            reason=reason,
            granted_by=request.user,
            is_active=is_active,
        )
        AuditLog.objects.create(
            actor=request.user,
            action="SET_TIME_ACCOMMODATION",
            target_type="User",
            target_id=str(target_user.id),
            after_json={"multiplier": raw_mult, "is_active": is_active, "reason": reason},
        )
        return Response(
            {
                "id": accomm.id,
                "user_id": target_user.id,
                "multiplier": f"{accomm.multiplier:.2f}",
                "reason": accomm.reason,
                "is_active": accomm.is_active,
            },
            status=status.HTTP_201_CREATED,
        )


class AdminOverviewView(APIView):
    permission_classes = [IsReviewerOrAdmin]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        consistency = audit_database_issues()
        return Response(
            {
                "counts": {
                    "users": User.objects.count(),
                    "learners": User.objects.filter(role=UserRole.LEARNER).count(),
                    "tracks": Track.objects.count(),
                    "levels": Level.objects.count(),
                    "llm_cases_active": LlmCase.objects.filter(status=LlmCaseStatus.ACTIVE).count(),
                    "llm_cases_reserve": LlmCase.objects.filter(status=LlmCaseStatus.RESERVE).count(),
                    "projects_validated": LargeProject.objects.filter(
                        status__in=[ProjectStatus.VALIDATED, ProjectStatus.FROZEN]
                    ).count(),
                    "attempts_total": Attempt.objects.count(),
                    "attempts_active": Attempt.objects.filter(status=AttemptStatus.ACTIVE).count(),
                    "attempts_eval_error": Attempt.objects.filter(status=AttemptStatus.EVAL_ERROR).count(),
                    "evaluations_total": Evaluation.objects.count(),
                    "open_disputes": Dispute.objects.filter(status=DisputeStatus.OPEN).count(),
                    "open_flags": IntegrityFlag.objects.filter(status=FlagStatus.OPEN).count(),
                    "llm_calls_failed": LlmCallLog.objects.filter(status=LlmCallStatus.FAILED).count(),
                    "vector_outbox_pending": VectorOutbox.objects.filter(status=OutboxStatus.PENDING).count(),
                },
                "consistency": consistency,
            }
        )


class AdminConsistencyReconcileView(APIView):
    permission_classes = [IsAdminRole]

    @extend_schema(request=None, responses={200: OpenApiTypes.OBJECT})
    def post(self, request):
        result = reconcile_database_consistency(actor=request.user)
        return Response(result, status=status.HTTP_200_OK)


class AdminUserListView(APIView):
    permission_classes = [IsAdminRole]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        qs = User.objects.all().select_related("profile").order_by("-created_at", "id")
        search = (request.query_params.get("search") or "").strip()
        role = (request.query_params.get("role") or "").strip().upper()
        if search:
            qs = qs.filter(Q(email__icontains=search) | Q(profile__display_name__icontains=search))
        if role in {UserRole.LEARNER, UserRole.REVIEWER, UserRole.ADMIN}:
            qs = qs.filter(role=role)

        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        user_ids = [u.id for u in page]

        ledger_totals = dict(
            XpLedger.objects.filter(user_id__in=user_ids)
            .values("user_id")
            .annotate(total=Sum("amount"))
            .values_list("user_id", "total")
        )
        attempt_counts = dict(
            Attempt.objects.filter(user_id__in=user_ids)
            .values("user_id")
            .annotate(c=Count("id"))
            .values_list("user_id", "c")
        )
        passed_counts = dict(
            LevelProgress.objects.filter(user_id__in=user_ids, state=ProgressState.PASSED)
            .values("user_id")
            .annotate(c=Count("id"))
            .values_list("user_id", "c")
        )
        now = timezone.now()
        accomm_map: dict[int, str] = {}
        for ac in TimeAccommodation.objects.filter(user_id__in=user_ids, is_active=True).order_by("-created_at"):
            if ac.user_id not in accomm_map and (ac.expires_at is None or ac.expires_at > now):
                accomm_map[ac.user_id] = f"{ac.multiplier:.2f}"

        data = []
        for u in page:
            profile = getattr(u, "profile", None)
            total_xp = profile.total_xp if profile else 0
            ledger_xp = int(ledger_totals.get(u.id) or 0)
            data.append(
                {
                    "id": u.id,
                    "email": u.email,
                    "display_name": profile.display_name if profile else u.email.split("@")[0],
                    "role": u.role,
                    "is_active": u.is_active,
                    "total_xp": total_xp,
                    "ledger_xp": ledger_xp,
                    "xp_consistent": total_xp == ledger_xp,
                    "current_streak": profile.current_streak if profile else 0,
                    "longest_streak": profile.longest_streak if profile else 0,
                    "active_accommodation_multiplier": accomm_map.get(u.id, "1.00"),
                    "attempts_count": int(attempt_counts.get(u.id) or 0),
                    "passed_levels_count": int(passed_counts.get(u.id) or 0),
                    "date_joined": u.created_at.isoformat(),
                }
            )
        return paginator.get_paginated_response(data)


class AdminUserUpdateView(APIView):
    permission_classes = [IsAdminRole]

    @extend_schema(request=OpenApiTypes.OBJECT, responses={200: OpenApiTypes.OBJECT})
    @transaction.atomic
    def patch(self, request, user_id: int):
        target = get_object_or_404(User, pk=user_id)
        before = {"role": target.role, "is_active": target.is_active}

        if "role" in request.data:
            new_role = str(request.data["role"]).upper()
            if new_role not in {UserRole.LEARNER, UserRole.REVIEWER, UserRole.ADMIN}:
                raise ApiDomainError(
                    code="VALIDATION_ERROR",
                    message="role must be LEARNER, REVIEWER, or ADMIN.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            if target.id == request.user.id and new_role != UserRole.ADMIN:
                raise ApiDomainError(
                    code="SELF_DEMOTION_FORBIDDEN",
                    message="You cannot remove your own ADMIN role.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            target.role = new_role
            target.is_staff = new_role == UserRole.ADMIN

        if "is_active" in request.data:
            new_active = bool(request.data["is_active"])
            if target.id == request.user.id and not new_active:
                raise ApiDomainError(
                    code="SELF_DEACTIVATION_FORBIDDEN",
                    message="You cannot deactivate your own active admin account.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            target.is_active = new_active

        target.save(update_fields=["role", "is_staff", "is_active"])
        AuditLog.objects.create(
            actor=request.user,
            action="UPDATE_USER_ACCESS",
            target_type="User",
            target_id=str(target.id),
            before_json=before,
            after_json={"role": target.role, "is_active": target.is_active},
        )
        return Response({"id": target.id, "email": target.email, "role": target.role, "is_active": target.is_active})


class AdminAttemptListView(APIView):
    permission_classes = [IsReviewerOrAdmin]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        qs = (
            Attempt.objects.all()
            .select_related("user", "user__profile", "track", "level", "submission__evaluation")
            .order_by("-created_at")
        )
        status_filter = (request.query_params.get("status") or "").strip().upper()
        track_filter = (request.query_params.get("track") or "").strip()
        user_id_filter = (request.query_params.get("user_id") or "").strip()

        if status_filter and status_filter != "ALL":
            qs = qs.filter(status=status_filter)
        if track_filter:
            qs = qs.filter(track__slug=track_filter)
        if user_id_filter.isdigit():
            qs = qs.filter(user_id=int(user_id_filter))

        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        data = []
        for a in page:
            sub = getattr(a, "submission", None)
            ev = getattr(sub, "evaluation", None) if sub else None
            profile = getattr(a.user, "profile", None)
            data.append(
                {
                    "id": str(a.id),
                    "user_id": a.user_id,
                    "user_email": a.user.email,
                    "display_name": profile.display_name if profile else a.user.email,
                    "track": a.track.slug,
                    "level_number": a.level.number,
                    "case_kind": a.case_kind,
                    "status": a.status,
                    "counted": a.counted,
                    "started_at": a.started_at.isoformat() if a.started_at else None,
                    "deadline_at": a.deadline_at.isoformat() if a.deadline_at else None,
                    "submitted_at": a.submitted_at.isoformat() if a.submitted_at else None,
                    "total_score": f"{ev.total_score:.1f}" if ev else None,
                    "passed": ev.passed if ev else None,
                    "created_at": a.created_at.isoformat(),
                }
            )
        return paginator.get_paginated_response(data)


class AdminLlmCallLogListView(APIView):
    permission_classes = [IsReviewerOrAdmin]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        qs = LlmCallLog.objects.all().order_by("-created_at", "-id")
        status_filter = (request.query_params.get("status") or "").strip().upper()
        purpose_filter = (request.query_params.get("purpose") or "").strip().upper()
        if status_filter and status_filter != "ALL":
            qs = qs.filter(status=status_filter)
        if purpose_filter and purpose_filter != "ALL":
            qs = qs.filter(purpose=purpose_filter)

        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        data = [
            {
                "id": log.id,
                "attempt_id": str(log.attempt_id) if log.attempt_id else None,
                "purpose": log.purpose,
                "model": log.model,
                "status": log.status,
                "latency_ms": log.latency_ms,
                "tokens_in": log.tokens_in,
                "tokens_out": log.tokens_out,
                "error_message": log.error_message,
                "created_at": log.created_at.isoformat(),
            }
            for log in page
        ]
        return paginator.get_paginated_response(data)


class AdminAuditLogListView(APIView):
    permission_classes = [IsAdminRole]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        qs = AuditLog.objects.all().select_related("actor").order_by("-created_at", "-id")
        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        data = [
            {
                "id": a.id,
                "actor_email": a.actor.email if a.actor else "system",
                "action": a.action,
                "target_type": a.target_type,
                "target_id": a.target_id,
                "after_json": a.after_json,
                "created_at": a.created_at.isoformat(),
            }
            for a in page
        ]
        return paginator.get_paginated_response(data)
