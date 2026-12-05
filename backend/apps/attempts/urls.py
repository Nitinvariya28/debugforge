"""URL routes for attempt lifecycle endpoints."""

from django.urls import path

from apps.attempts.views import (
    AttemptDetailView,
    AttemptDownloadView,
    AttemptDraftView,
    AttemptHintView,
    AttemptStartView,
    AttemptSubmitView,
    AttemptUploadView,
)

urlpatterns = [
    path("attempts", AttemptStartView.as_view(), name="attempt-start"),
    path("attempts/<uuid:attempt_id>", AttemptDetailView.as_view(), name="attempt-detail"),
    path("attempts/<uuid:attempt_id>/draft", AttemptDraftView.as_view(), name="attempt-draft"),
    path("attempts/<uuid:attempt_id>/submit", AttemptSubmitView.as_view(), name="attempt-submit"),
    path("attempts/<uuid:attempt_id>/report-upload", AttemptUploadView.as_view(), name="attempt-upload"),
    path("attempts/<uuid:attempt_id>/download", AttemptDownloadView.as_view(), name="attempt-download"),
    path("attempts/<uuid:attempt_id>/hint", AttemptHintView.as_view(), name="attempt-hint"),
]
