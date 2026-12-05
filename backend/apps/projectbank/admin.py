from django.contrib import admin

from apps.projectbank.models import LargeProject, ProjectAssignment, ProjectBrief, ReferenceFinding


@admin.register(LargeProject)
class LargeProjectAdmin(admin.ModelAdmin):
    list_display = ["id", "code", "version", "title", "status", "is_master", "time_limit_hours", "pass_mark"]
    list_filter = ["status", "is_master"]
    search_fields = ["code", "title"]


@admin.register(ProjectBrief)
class ProjectBriefAdmin(admin.ModelAdmin):
    list_display = ["id", "project", "level_number", "time_limit_override_seconds"]
    list_filter = ["level_number"]
    list_select_related = ["project"]


@admin.register(ReferenceFinding)
class ReferenceFindingAdmin(admin.ModelAdmin):
    list_display = ["id", "finding_key", "owner_type", "project", "llm_case", "severity", "category", "weight"]
    list_filter = ["owner_type", "severity", "category"]
    search_fields = ["finding_key", "title"]
    list_select_related = ["project", "llm_case"]


@admin.register(ProjectAssignment)
class ProjectAssignmentAdmin(admin.ModelAdmin):
    list_display = ["id", "user", "project", "brief_level", "cycle_no", "assigned_at"]
    search_fields = ["user__email", "project__code"]
    list_select_related = ["user", "project"]
