"""Attempt evaluation result API with strict pass-gated reference reveal."""

from __future__ import annotations

from datetime import timedelta

from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.attempts.models import Attempt, AttemptCaseKind
from apps.attempts.timer import enforce_if_expired
from apps.common.exceptions import ApiDomainError
from apps.common.permissions import IsAttemptOwner
from apps.progression.models import XpLedger
from apps.projectbank.models import ReferenceFinding


class AttemptResultView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request, attempt_id):
        enforce_if_expired(attempt_id)
        attempt = get_object_or_404(
            Attempt.objects.select_related(
                "level",
                "level__rubric",
                "llm_case",
                "assignment",
                "assignment__project",
            ),
            pk=attempt_id,
        )
        if not IsAttemptOwner().has_object_permission(request, self, attempt):
            raise ApiDomainError(
                code="PERMISSION_DENIED",
                message="You do not have permission to view this result.",
                status_code=status.HTTP_403_FORBIDDEN,
            )

        submission = getattr(attempt, "submission", None)
        evaluation = getattr(submission, "evaluation", None) if submission else None
        if evaluation is None:
            raise ApiDomainError(
                code="NOT_EVALUATED_YET",
                message="Attempt has not been evaluated yet.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        feedback = evaluation.feedback_json or {}
        pass_mark = (
            attempt.level.pass_mark_override
            if attempt.level.pass_mark_override is not None
            else evaluation.rubric.pass_mark
        )
        xp_awarded = sum(
            XpLedger.objects.filter(user=request.user, attempt=attempt).values_list("amount", flat=True)
        )
        can_dispute = (
            (timezone.now() - evaluation.evaluated_at) <= timedelta(days=7)
            and not hasattr(evaluation, "dispute")
        )

        # Strict Reference Isolation: reveal solution ONLY if passed == True
        reference_reveal = None
        if evaluation.passed:
            if attempt.case_kind == AttemptCaseKind.LLM_CASE and attempt.llm_case:
                rfs = ReferenceFinding.objects.filter(llm_case=attempt.llm_case).order_by("finding_key")
                reference_reveal = {
                    "reference_solution_md": attempt.llm_case.reference_solution_md,
                    "reference_findings": [
                        {
                            "finding_key": rf.finding_key,
                            "title": rf.title,
                            "category": rf.category,
                            "severity": rf.severity,
                            "evidence": rf.evidence_json,
                            "root_cause_md": rf.root_cause_md,
                            "accepted_fixes_md": rf.accepted_fixes_md,
                        }
                        for rf in rfs
                    ],
                    "finding_chains": [],
                }
            elif attempt.assignment_id:
                proj = attempt.assignment.project
                brief_lvl = attempt.assignment.brief_level
                rfs = [
                    rf
                    for rf in ReferenceFinding.objects.filter(project=proj).order_by("finding_key")
                    if brief_lvl in (rf.brief_levels_json or [])
                ]
                reference_reveal = {
                    "reference_solution_md": None,
                    "reference_findings": [
                        {
                            "finding_key": rf.finding_key,
                            "title": rf.title,
                            "category": rf.category,
                            "severity": rf.severity,
                            "evidence": rf.evidence_json,
                            "root_cause_md": rf.root_cause_md,
                            "accepted_fixes_md": rf.accepted_fixes_md,
                        }
                        for rf in rfs
                    ],
                    "finding_chains": proj.finding_chains_json if brief_lvl == 15 else [],
                }

        return Response(
            {
                "evaluation_id": evaluation.id,
                "attempt_id": str(attempt.id),
                "status": attempt.status,
                "total_score": f"{evaluation.total_score:.1f}",
                "pass_mark": f"{pass_mark:.1f}",
                "passed": evaluation.passed,
                "gate_applied": evaluation.gate_applied,
                "matched_summary": {
                    "matched_count": feedback.get("matched_count", 0),
                    "total_reference_count": feedback.get("total_reference_count", 0),
                },
                "criteria_marks": evaluation.criteria_json,
                "missed_categories": feedback.get("missed_categories", []),
                "false_positives": feedback.get("false_positives", []),
                "feedback": {
                    "strengths": feedback.get("strengths", []),
                    "notes": feedback.get("notes", ""),
                },
                "xp_awarded": xp_awarded,
                "can_dispute": can_dispute,
                "reference_reveal": reference_reveal,
            }
        )
