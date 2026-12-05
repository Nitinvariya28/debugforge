"""URL routes for evaluation disputes and admin/reviewer operations."""

from django.urls import path

from apps.adminops.views import (
    AdminDisputeListView,
    AdminDisputeResolveView,
    AdminIntegrityFlagListView,
    AdminIntegrityFlagReviewView,
    AdminUserAccommodationView,
    AdminVoidAttemptView,
    EvaluationDisputeCreateView,
)

urlpatterns = [
    path(
        "evaluations/<int:evaluation_id>/dispute",
        EvaluationDisputeCreateView.as_view(),
        name="evaluation-dispute",
    ),
    path("admin/disputes", AdminDisputeListView.as_view(), name="admin-disputes"),
    path(
        "admin/disputes/<int:dispute_id>/resolve",
        AdminDisputeResolveView.as_view(),
        name="admin-dispute-resolve",
    ),
    path(
        "admin/integrity-flags",
        AdminIntegrityFlagListView.as_view(),
        name="admin-integrity-flags",
    ),
    path(
        "admin/integrity-flags/<int:flag_id>/review",
        AdminIntegrityFlagReviewView.as_view(),
        name="admin-integrity-flag-review",
    ),
    path(
        "admin/attempts/<uuid:attempt_id>/void",
        AdminVoidAttemptView.as_view(),
        name="admin-attempt-void",
    ),
    path(
        "admin/users/<int:user_id>/accommodation",
        AdminUserAccommodationView.as_view(),
        name="admin-user-accommodation",
    ),
]
