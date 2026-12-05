"""URL routes for curriculum levels."""

from django.urls import path

from apps.curriculum.views import TrackLevelsView

urlpatterns = [
    path("tracks/<slug:slug>/levels", TrackLevelsView.as_view(), name="track-levels"),
]
