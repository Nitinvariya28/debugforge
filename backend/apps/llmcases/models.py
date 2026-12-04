"""Dynamic L1-L10 LLM case storage and served-case deduplication history."""

from __future__ import annotations

from django.conf import settings
from django.db import models
from django.utils import timezone


class LlmCaseStatus(models.TextChoices):
    DRAFT = "DRAFT", "Draft"
    ACTIVE = "ACTIVE", "Active"
    RESERVE = "RESERVE", "Reserve"
    RETIRED = "RETIRED", "Retired"


class LlmCase(models.Model):
    """Generated or reserve L1-L10 debugging case."""

    track = models.ForeignKey(
        "catalog.Track",
        on_delete=models.PROTECT,
        related_name="llm_cases",
    )
    level = models.ForeignKey(
        "curriculum.Level",
        on_delete=models.PROTECT,
        related_name="llm_cases",
    )
    scenario_md = models.TextField()
    learner_task_md = models.TextField()
    evidence_json = models.JSONField(default=list)
    reference_solution_md = models.TextField()
    fingerprint_json = models.JSONField(default=dict)
    status = models.CharField(
        max_length=16,
        choices=LlmCaseStatus.choices,
        default=LlmCaseStatus.DRAFT,
    )
    generator_model = models.CharField(max_length=80, blank=True, default="")
    validator_json = models.JSONField(default=dict, blank=True)
    prompt_version = models.CharField(max_length=32, blank=True, default="")
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        db_table = "llmcases_llm_case"
        indexes = [
            models.Index(
                fields=["track", "level", "status", "created_at"],
                name="idx_llmcase_pool",
            ),
        ]

    def __str__(self) -> str:
        return f"LlmCase #{self.pk} ({self.track.slug} L{self.level.number})"


class ServedCase(models.Model):
    """Tracks which L1-10 cases have already been served to a learner."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="served_cases",
    )
    llm_case = models.ForeignKey(
        LlmCase,
        on_delete=models.PROTECT,
        related_name="served_records",
    )
    first_attempt_id = models.UUIDField(null=True, blank=True, db_index=True)
    served_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        db_table = "llmcases_served_case"
        constraints = [
            models.UniqueConstraint(fields=["user", "llm_case"], name="uq_served_user_case"),
        ]

    def __str__(self) -> str:
        return f"Served({self.user_id}, case={self.llm_case_id})"
