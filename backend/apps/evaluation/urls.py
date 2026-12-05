"""URL routes for evaluation results."""

from django.urls import path

from apps.evaluation.views import AttemptResultView

urlpatterns = [
    path("attempts/<uuid:attempt_id>/result", AttemptResultView.as_view(), name="attempt-result"),
]
