"""URL routes for gamification achievements."""

from django.urls import path

from apps.gamification.views import MeAchievementsView

urlpatterns = [
    path("me/achievements", MeAchievementsView.as_view(), name="me-achievements"),
]
