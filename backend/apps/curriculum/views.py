"""Track levels API view computing effective time limits and start eligibility."""

from __future__ import annotations

from decimal import Decimal
import math

from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import TimeAccommodation
from apps.attempts.models import Attempt, AttemptStatus
from apps.catalog.models import Track
from apps.curriculum.models import Level
from apps.progression.models import LevelProgress, ProgressState
from apps.progression.rules_engine import can_start_attempt
from apps.progression.services import build_attempt_rule_snapshot, load_rule_settings


class TrackLevelsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request, slug: str):
        track = get_object_or_404(Track, slug=slug, is_active=True)
        now = timezone.now()
        rules = load_rule_settings()

        accomm = (
            TimeAccommodation.objects.filter(user=request.user, is_active=True)
            .order_by("-created_at")
            .first()
        )
        multiplier = accomm.multiplier if (accomm and (accomm.expires_at is None or accomm.expires_at > now)) else Decimal("1.00")

        progress_map = {
            lp.level_id: lp
            for lp in LevelProgress.objects.filter(user=request.user, track=track)
        }
        active_attempt = Attempt.objects.filter(
            user=request.user,
            track=track,
            status__in=[AttemptStatus.PREPARING, AttemptStatus.ACTIVE],
        ).first()

        levels_data = []
        levels = Level.objects.filter(track=track).select_related("rubric").order_by("number")
        for lvl in levels:
            lp = progress_map.get(lvl.id)
            state = lp.state if lp else (ProgressState.AVAILABLE if lvl.number == 1 else ProgressState.LOCKED)
            if active_attempt and active_attempt.level_id == lvl.id:
                state = ProgressState.IN_PROGRESS

            snap = build_attempt_rule_snapshot(request.user, track, lvl, now)
            decision = can_start_attempt(snap, rules, now)
            pass_mark = lvl.pass_mark_override if lvl.pass_mark_override is not None else lvl.rubric.pass_mark
            scaled_seconds = math.ceil(lvl.time_limit_seconds * float(multiplier))

            levels_data.append(
                {
                    "number": lvl.number,
                    "stage": lvl.stage,
                    "title": lvl.title,
                    "case_source": lvl.case_source,
                    "time_limit_seconds": scaled_seconds,
                    "pass_mark": f"{pass_mark:.1f}",
                    "state": state,
                    "best_score": f"{lp.best_score:.1f}" if (lp and lp.best_score is not None) else None,
                    "locked_until": lp.locked_until.isoformat() if (lp and lp.locked_until) else None,
                    "can_start": decision.allowed,
                    "block_reason": decision.error_code,
                    "active_attempt_id": str(active_attempt.id) if (active_attempt and active_attempt.level_id == lvl.id) else None,
                }
            )

        return Response(
            {
                "track": track.slug,
                "total_levels": track.total_levels,
                "levels": levels_data,
            }
        )
