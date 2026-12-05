"""Achievement listing API."""

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.gamification.models import Achievement, UserAchievement


class MeAchievementsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        earned_map = {
            ua.achievement_id: ua.earned_at
            for ua in UserAchievement.objects.filter(user=request.user).select_related("achievement")
        }
        earned = []
        locked = []
        for ach in Achievement.objects.filter(is_active=True).order_by("slug"):
            payload = {
                "slug": ach.slug,
                "title": ach.title,
                "description": ach.description,
                "badge_icon": ach.badge_icon,
                "xp_reward": ach.xp_reward,
            }
            if ach.id in earned_map:
                payload["earned_at"] = earned_map[ach.id].isoformat()
                earned.append(payload)
            else:
                locked.append(payload)
        return Response({"earned": earned, "locked": locked})
