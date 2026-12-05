"""URL routes for learner progression and XP."""

from django.urls import path

from apps.progression.views import MeProgressView, MeXpView

urlpatterns = [
    path("me/progress", MeProgressView.as_view(), name="me-progress"),
    path("me/xp", MeXpView.as_view(), name="me-xp"),
]
