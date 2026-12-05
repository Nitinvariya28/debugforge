"""Learner category mastery analytics and remediation advice API."""

from __future__ import annotations

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.curriculum.management.commands.seed_curriculum import ALL_CATEGORIES
from apps.evaluation.models import FindingMatch
from apps.progression.models import LevelProgress


class MeAnalyticsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        totals: dict[str, list[float]] = {cat: [] for cat in ALL_CATEGORIES}
        matches = FindingMatch.objects.filter(
            evaluation__submission__attempt__user=request.user
        ).select_related("reference_finding")

        for match in matches:
            cat = match.reference_finding.category
            totals.setdefault(cat, []).append(float(match.credit))

        category_mastery = {
            cat: round(sum(vals) / len(vals), 2) if vals else 0.0
            for cat, vals in totals.items()
        }
        weak_categories = [
            cat for cat, vals in totals.items() if vals and (sum(vals) / len(vals)) < 0.70
        ]

        three_fail_levels = list(
            LevelProgress.objects.filter(user=request.user, consecutive_fails__gte=3)
            .select_related("track", "level")
            .values("track__slug", "level__number")
        )
        recommended_notes = [
            {
                "category": cat,
                "title": f"Strengthen {cat.replace('_', ' ').title()}",
                "summary": f"Review root-cause checklists and static evidence patterns for {cat}.",
            }
            for cat in (weak_categories[:3] or ["security_privacy"])
        ]

        return Response(
            {
                "category_mastery": category_mastery,
                "weak_categories": weak_categories,
                "three_fail_levels": three_fail_levels,
                "recommended_notes": recommended_notes,
            }
        )
