from django.contrib import admin

from apps.llmcases.models import LlmCase, ServedCase


@admin.register(LlmCase)
class LlmCaseAdmin(admin.ModelAdmin):
    list_display = ["id", "track", "level", "status", "generator_model", "created_at"]
    list_filter = ["status", "track"]
    search_fields = ["track__slug", "scenario_md"]
    list_select_related = ["track", "level"]


@admin.register(ServedCase)
class ServedCaseAdmin(admin.ModelAdmin):
    list_display = ["id", "user", "llm_case", "first_attempt_id", "served_at"]
    search_fields = ["user__email"]
    list_select_related = ["user", "llm_case"]
