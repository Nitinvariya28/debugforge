from django.contrib import admin

from apps.progression.models import LevelProgress, XpLedger


@admin.register(LevelProgress)
class LevelProgressAdmin(admin.ModelAdmin):
    list_display = ["id", "user", "track", "level", "state", "best_score", "consecutive_fails", "locked_until"]
    list_filter = ["state", "track"]
    search_fields = ["user__email", "track__slug"]
    list_select_related = ["user", "track", "level"]


@admin.register(XpLedger)
class XpLedgerAdmin(admin.ModelAdmin):
    list_display = ["id", "user", "amount", "reason", "attempt", "created_at"]
    list_filter = ["reason"]
    search_fields = ["user__email"]
    list_select_related = ["user", "attempt"]
