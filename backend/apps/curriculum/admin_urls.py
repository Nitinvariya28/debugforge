"""Admin URL routes for tracks, levels, rubrics, and rule configurations."""

from rest_framework.routers import DefaultRouter

from apps.curriculum.admin_views import (
    AdminLevelViewSet,
    AdminRubricViewSet,
    AdminRuleConfigViewSet,
    AdminTrackViewSet,
)

router = DefaultRouter(trailing_slash=False)
router.register("admin/tracks", AdminTrackViewSet, basename="admin-tracks")
router.register("admin/levels", AdminLevelViewSet, basename="admin-levels")
router.register("admin/rubrics", AdminRubricViewSet, basename="admin-rubrics")
router.register("admin/rule-config", AdminRuleConfigViewSet, basename="admin-rule-config")

urlpatterns = router.urls
