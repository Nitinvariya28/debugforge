"""URL routes for evaluation disputes and admin/reviewer operations."""

from django.urls import path

from apps.adminops.views import (
    AdminAttemptListView,
    AdminAuditLogListView,
    AdminConsistencyReconcileView,
    AdminDisputeListView,
    AdminDisputeResolveView,
    AdminIntegrityFlagListView,
    AdminIntegrityFlagReviewView,
    AdminLlmCallLogListView,
    AdminOverviewView,
    AdminUserAccommodationView,
    AdminUserListView,
    AdminUserUpdateView,
    AdminVoidAttemptView,
    EvaluationDisputeCreateView,
)

urlpatterns = [
    path(
        "evaluations/<int:evaluation_id>/dispute",
        EvaluationDisputeCreateView.as_view(),
        name="evaluation-dispute",
    ),
    path("admin/overview", AdminOverviewView.as_view(), name="admin-overview"),
    path(
        "admin/consistency/reconcile",
        AdminConsistencyReconcileView.as_view(),
        name="admin-consistency-reconcile",
    ),
    path("admin/users", AdminUserListView.as_view(), name="admin-users"),
    path("admin/users/<int:user_id>", AdminUserUpdateView.as_view(), name="admin-user-update"),
    path(
        "admin/users/<int:user_id>/accommodation",
        AdminUserAccommodationView.as_view(),
        name="admin-user-accommodation",
    ),
    path("admin/attempts", AdminAttemptListView.as_view(), name="admin-attempts"),
    path(
        "admin/attempts/<uuid:attempt_id>/void",
        AdminVoidAttemptView.as_view(),
        name="admin-attempt-void",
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
    path("admin/llm-logs", AdminLlmCallLogListView.as_view(), name="admin-llm-logs"),
    path("admin/audit-logs", AdminAuditLogListView.as_view(), name="admin-audit-logs"),
]
