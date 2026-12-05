from django.contrib import admin

from apps.adminops.models import (
    AuditLog,
    Dispute,
    IntegrityFlag,
    LlmCallLog,
    PromptTemplate,
    VectorOutbox,
)

admin.site.site_header = "DebugForge Database & Operations Admin"
admin.site.site_title = "DebugForge Admin"
admin.site.index_title = "All Database Tables & Operations"


@admin.register(Dispute)
class DisputeAdmin(admin.ModelAdmin):
    list_display = ["id", "evaluation", "raised_by", "status", "resolved_by", "created_at", "resolved_at"]
    list_filter = ["status"]
    search_fields = ["raised_by__email", "reason_md"]
    list_select_related = ["evaluation", "raised_by", "resolved_by"]


@admin.register(IntegrityFlag)
class IntegrityFlagAdmin(admin.ModelAdmin):
    list_display = ["id", "attempt", "user", "flag_type", "similarity_score", "status", "reviewed_by", "created_at"]
    list_filter = ["status", "flag_type"]
    search_fields = ["user__email", "attempt__id"]
    list_select_related = ["attempt", "user", "reviewed_by"]


@admin.register(PromptTemplate)
class PromptTemplateAdmin(admin.ModelAdmin):
    list_display = ["id", "name", "version", "is_active", "created_at"]
    list_filter = ["name", "is_active"]


@admin.register(LlmCallLog)
class LlmCallLogAdmin(admin.ModelAdmin):
    list_display = ["id", "purpose", "model", "status", "latency_ms", "tokens_in", "tokens_out", "created_at"]
    list_filter = ["purpose", "status", "model"]
    search_fields = ["error_message", "attempt__id"]
    list_select_related = ["attempt"]


@admin.register(VectorOutbox)
class VectorOutboxAdmin(admin.ModelAdmin):
    list_display = ["id", "collection", "entity_type", "entity_id", "op", "status", "tries", "created_at"]
    list_filter = ["collection", "op", "status"]
    search_fields = ["entity_id", "last_error"]


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ["id", "actor", "action", "target_type", "target_id", "created_at"]
    list_filter = ["action", "target_type"]
    search_fields = ["actor__email", "target_id"]
    list_select_related = ["actor"]
