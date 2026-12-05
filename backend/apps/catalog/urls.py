"""URL routes for track catalog."""

from django.urls import path

from apps.catalog.views import TrackDetailView, TrackListView

urlpatterns = [
    path("tracks", TrackListView.as_view(), name="track-list"),
    path("tracks/<slug:slug>", TrackDetailView.as_view(), name="track-detail"),
]
