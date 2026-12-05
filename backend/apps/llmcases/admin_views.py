"""Reviewer/Admin APIs for L1-L10 LLM case inspection and promotion."""

from __future__ import annotations

from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.adminops.models import AuditLog
from apps.common.exceptions import ApiDomainError
from apps.common.pagination import StandardPagination
from apps.common.permissions import IsReviewerOrAdmin
from apps.llmcases.models import LlmCase, LlmCaseStatus
from apps.projectbank.models import ReferenceFinding


class AdminCaseListView(APIView):
    permission_classes = [IsReviewerOrAdmin]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        qs = LlmCase.objects.all().select_related("track", "level").order_by("-created_at")
        track = request.query_params.get("track")
        level = request.query_params.get("level")
        case_status = request.query_params.get("status")
        if track:
            qs = qs.filter(track__slug=track)
        if level:
            qs = qs.filter(level__number=int(level))
        if case_status:
            qs = qs.filter(status=case_status)

        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        data = [
            {
                "id": c.id,
                "track": c.track.slug,
                "level_number": c.level.number,
                "status": c.status,
                "scenario_md": c.scenario_md,
                "generator_model": c.generator_model,
                "findings": [
                    {"finding_key": rf.finding_key, "title": rf.title, "severity": rf.severity}
                    for rf in ReferenceFinding.objects.filter(llm_case=c)
                ],
                "created_at": c.created_at.isoformat(),
            }
            for c in page
        ]
        return paginator.get_paginated_response(data)


class AdminCasePromoteView(APIView):
    permission_classes = [IsReviewerOrAdmin]

    @extend_schema(request=OpenApiTypes.OBJECT, responses={200: OpenApiTypes.OBJECT})
    def post(self, request, case_id: int):
        case = get_object_or_404(LlmCase, pk=case_id)
        target_status = request.data.get("target_status")
        if target_status not in (LlmCaseStatus.RESERVE, LlmCaseStatus.RETIRED):
            raise ApiDomainError(
                code="VALIDATION_ERROR",
                message="target_status must be RESERVE or RETIRED.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        prev = case.status
        case.status = target_status
        case.save(update_fields=["status"])
        AuditLog.objects.create(
            actor=request.user,
            action="PROMOTE_LLM_CASE",
            target_type="LlmCase",
            target_id=str(case.pk),
            before_json={"status": prev},
            after_json={"status": target_status},
        )
        return Response({"id": case.id, "status": case.status})
