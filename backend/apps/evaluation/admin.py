from django.contrib import admin

from apps.evaluation.models import Evaluation, EvaluationRun, FindingMatch


@admin.register(Evaluation)
class EvaluationAdmin(admin.ModelAdmin):
    list_display = ["id", "submission", "total_score", "passed", "gate_applied", "status", "evaluated_at"]
    list_filter = ["passed", "gate_applied", "status"]
    search_fields = ["submission__attempt__user__email", "submission__attempt__id"]
    list_select_related = ["submission", "submission__attempt", "rubric"]


@admin.register(EvaluationRun)
class EvaluationRunAdmin(admin.ModelAdmin):
    list_display = ["id", "evaluation", "run_no", "model", "tokens_in", "tokens_out", "latency_ms", "created_at"]
    list_filter = ["model"]
    list_select_related = ["evaluation"]


@admin.register(FindingMatch)
class FindingMatchAdmin(admin.ModelAdmin):
    list_display = ["id", "evaluation", "reference_finding", "credit"]
    list_select_related = ["evaluation", "reference_finding"]
