from django.contrib import admin

from apps.catalog.models import Track


@admin.register(Track)
class TrackAdmin(admin.ModelAdmin):
    list_display = ["id", "slug", "name", "family", "track_type", "total_levels", "projects_eligible_count", "is_active"]
    list_filter = ["family", "track_type", "is_active"]
    search_fields = ["slug", "name"]
