"""Admin URL routes for project bank management."""

from django.urls import path
from rest_framework.routers import DefaultRouter

from apps.projectbank.admin_views import (
    AdminProjectFindingDetailView,
    AdminProjectFindingsView,
    AdminProjectPublishView,
    AdminProjectViewSet,
    AdminProjectZipUploadView,
)

router = DefaultRouter(trailing_slash=False)
router.register("admin/projects", AdminProjectViewSet, basename="admin-projects")

urlpatterns = [
    *router.urls,
    path(
        "admin/projects/<int:project_id>/upload-zip",
        AdminProjectZipUploadView.as_view(),
        name="admin-project-upload-zip",
    ),
    path(
        "admin/projects/<int:project_id>/findings",
        AdminProjectFindingsView.as_view(),
        name="admin-project-findings",
    ),
    path(
        "admin/projects/<int:project_id>/findings/<int:finding_id>",
        AdminProjectFindingDetailView.as_view(),
        name="admin-project-finding-detail",
    ),
    path(
        "admin/projects/<int:project_id>/publish",
        AdminProjectPublishView.as_view(),
        name="admin-project-publish",
    ),
]
