"""Learner progress summary and XP ledger API views."""

from __future__ import annotations

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Profile
from apps.attempts.models import Attempt, AttemptStatus
from apps.catalog.models import Track
from apps.common.pagination import StandardPagination
from apps.progression.models import LevelProgress, ProgressState, XpLedger


class MeProgressView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        active = (
            Attempt.objects.filter(
                user=request.user,
                status__in=[AttemptStatus.PREPARING, AttemptStatus.ACTIVE],
            )
            .select_related("track", "level")
            .first()
        )
        active_payload = (
            {
                "id": str(active.id),
                "track": active.track.slug,
                "level_number": active.level.number,
                "status": active.status,
                "deadline_at": active.deadline_at.isoformat() if active.deadline_at else None,
            }
            if active
            else None
        )

        progress_rows = LevelProgress.objects.filter(user=request.user).select_related("track", "level")
        passed_by_track: dict[int, int] = {}
        highest_by_track: dict[int, int] = {}
        for lp in progress_rows:
            if lp.state == ProgressState.PASSED:
                passed_by_track[lp.track_id] = passed_by_track.get(lp.track_id, 0) + 1
            if lp.state in (ProgressState.AVAILABLE, ProgressState.IN_PROGRESS):
                cur = highest_by_track.get(lp.track_id, 1)
                highest_by_track[lp.track_id] = max(cur, lp.level.number)

        tracks_summary = []
        for track in Track.objects.filter(is_active=True).order_by("slug"):
            passed_cnt = passed_by_track.get(track.id, 0)
            if passed_cnt > 0 or track.id in highest_by_track:
                tracks_summary.append(
                    {
                        "slug": track.slug,
                        "name": track.name,
                        "total_levels": track.total_levels,
                        "passed_levels": passed_cnt,
                        "current_level": min(track.total_levels, max(highest_by_track.get(track.id, 1), passed_cnt + 1)),
                    }
                )

        recent = [
            {
                "id": str(att.id),
                "track": att.track.slug,
                "level_number": att.level.number,
                "status": att.status,
                "created_at": att.created_at.isoformat(),
            }
            for att in Attempt.objects.filter(user=request.user).select_related("track", "level")[:10]
        ]
        return Response(
            {
                "active_attempt": active_payload,
                "tracks": tracks_summary,
                "recent_attempts": recent,
            }
        )


class MeXpView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        profile, _ = Profile.objects.get_or_create(user=request.user)
        qs = XpLedger.objects.filter(user=request.user).order_by("-created_at")
        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        results = [
            {
                "amount": entry.amount,
                "reason": entry.reason,
                "attempt_id": str(entry.attempt_id) if entry.attempt_id else None,
                "created_at": entry.created_at.isoformat(),
            }
            for entry in page
        ]
        paginated = paginator.get_paginated_response(results).data
        return Response({"total_xp": profile.total_xp, "ledger": paginated})
