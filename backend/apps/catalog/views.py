"""Track catalog API views."""

from __future__ import annotations

from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.attempts.models import Attempt, AttemptStatus
from apps.catalog.models import Track
from apps.common.pagination import StandardPagination
from apps.progression.models import LevelProgress, ProgressState
from apps.progression.services import load_rule_settings, missing_prerequisites_for_track


def _serialize_track(user, track: Track, min_projects: int) -> dict[str, object]:
    missing = missing_prerequisites_for_track(user, track)
    completed = LevelProgress.objects.filter(
        user=user, track=track, state=ProgressState.PASSED
    ).count()
    return {
        "slug": track.slug,
        "name": track.name,
        "family": track.family,
        "track_type": track.track_type,
        "total_levels": track.total_levels,
        "prerequisites": track.prerequisites_json or [],
        "unlocked": len(missing) == 0,
        "missing_prerequisites": missing,
        "projects_eligible_count": track.projects_eligible_count,
        "l11_14_available": track.projects_eligible_count >= min_projects,
        "completed_levels": completed,
    }


class TrackListView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(operation_id="tracks_list", responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        qs = Track.objects.filter(is_active=True).order_by("slug")
        track_type = request.query_params.get("track_type")
        family = request.query_params.get("family")
        search = request.query_params.get("search")
        if track_type:
            qs = qs.filter(track_type=track_type)
        if family:
            qs = qs.filter(family=family)
        if search:
            qs = qs.filter(name__icontains=search.strip())

        rules = load_rule_settings()
        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        data = [_serialize_track(request.user, t, rules.min_eligible_projects) for t in page]
        return paginator.get_paginated_response(data)


class TrackDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(operation_id="tracks_retrieve", responses={200: OpenApiTypes.OBJECT})
    def get(self, request, slug: str):
        track = get_object_or_404(Track, slug=slug, is_active=True)
        rules = load_rule_settings()
        payload = _serialize_track(request.user, track, rules.min_eligible_projects)
        active = Attempt.objects.filter(
            user=request.user,
            track=track,
            status__in=[AttemptStatus.PREPARING, AttemptStatus.ACTIVE],
        ).first()
        payload["description"] = track.description
        payload["active_attempt_id"] = str(active.id) if active else None
        return Response(payload)
