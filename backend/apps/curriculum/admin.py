from django.contrib import admin

from apps.curriculum.models import Level, Rubric, RuleConfig


@admin.register(Rubric)
class RubricAdmin(admin.ModelAdmin):
    list_display = ["id", "code", "version", "name", "max_words", "max_finding_blocks", "pass_mark", "is_active"]
    list_filter = ["is_active"]
    search_fields = ["code", "name"]


@admin.register(Level)
class LevelAdmin(admin.ModelAdmin):
    list_display = ["id", "track", "number", "stage", "title", "case_source", "time_limit_seconds", "rubric"]
    list_filter = ["stage", "case_source", "track"]
    search_fields = ["track__slug", "title"]
    list_select_related = ["track", "rubric"]


@admin.register(RuleConfig)
class RuleConfigAdmin(admin.ModelAdmin):
    list_display = ["id", "key", "version", "is_active", "active_from", "updated_by"]
    list_filter = ["is_active"]
    search_fields = ["key", "description"]
