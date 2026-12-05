from django.contrib import admin

from apps.attempts.models import Attempt, DownloadEvent, HintUsage, ReportDraft, Submission


@admin.register(Attempt)
class AttemptAdmin(admin.ModelAdmin):
    list_display = ["id", "user", "track", "level", "attempt_no", "case_kind", "status", "counted", "started_at", "deadline_at"]
    list_filter = ["status", "case_kind", "counted", "track"]
    search_fields = ["id", "user__email", "track__slug"]
    list_select_related = ["user", "track", "level"]


@admin.register(ReportDraft)
class ReportDraftAdmin(admin.ModelAdmin):
    list_display = ["id", "attempt", "version", "word_count", "saved_at"]
    search_fields = ["attempt__id", "attempt__user__email"]
    list_select_related = ["attempt"]


@admin.register(Submission)
class SubmissionAdmin(admin.ModelAdmin):
    list_display = ["id", "attempt", "source", "word_count", "submitted_at"]
    list_filter = ["source"]
    search_fields = ["attempt__id", "attempt__user__email"]
    list_select_related = ["attempt"]


@admin.register(HintUsage)
class HintUsageAdmin(admin.ModelAdmin):
    list_display = ["id", "attempt", "hint_number", "xp_penalty_pct", "created_at"]
    list_select_related = ["attempt"]


@admin.register(DownloadEvent)
class DownloadEventAdmin(admin.ModelAdmin):
    list_display = ["id", "attempt", "user", "watermark_hash", "downloaded_at"]
    search_fields = ["user__email", "watermark_hash"]
    list_select_related = ["attempt", "user"]
