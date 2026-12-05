"""URL routes for learner analytics."""

from django.urls import path

from apps.analytics.views import MeAnalyticsView

urlpatterns = [
    path("me/analytics", MeAnalyticsView.as_view(), name="me-analytics"),
]
