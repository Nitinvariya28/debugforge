"""Disputes, integrity flags, prompt registry, LLM logs, vector outbox, and audit log."""

from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class DisputeStatus(models.TextChoices):
    OPEN = "OPEN", "Open"
    UNDER_REVIEW = "UNDER_REVIEW", "Under Review"
    UPHELD = "UPHELD", "Upheld"
    OVERRIDDEN = "OVERRIDDEN", "Score Overridden"
    VOIDED = "VOIDED", "Attempt Voided"
    REJECTED = "REJECTED", "Rejected"


class FlagType(models.TextChoices):
    SIMILARITY_HIGH = "SIMILARITY_HIGH", "High Similarity"
    PROMPT_INJECTION = "PROMPT_INJECTION", "Prompt Injection"
    DOWNLOAD_ANOMALY = "DOWNLOAD_ANOMALY", "Download Anomaly"
    JUDGE_SPREAD = "JUDGE_SPREAD", "Judge Score Spread"


class FlagStatus(models.TextChoices):
    OPEN = "OPEN", "Open"
    CLEARED = "CLEARED", "Cleared"
    CONFIRMED = "CONFIRMED", "Confirmed"


class PromptName(models.TextChoices):
    GENERATOR = "GENERATOR", "Case Generator"
    VALIDATOR = "VALIDATOR", "Case Validator"
    JUDGE = "JUDGE", "Report Judge"
    HINT_WRITER = "HINT_WRITER", "Hint Writer"


class LlmCallStatus(models.TextChoices):
    SUCCESS = "SUCCESS", "Success"
    REPAIRED = "REPAIRED", "Repaired"
    FAILED = "FAILED", "Failed"


class OutboxOp(models.TextChoices):
    UPSERT = "UPSERT", "Upsert"
    DELETE = "DELETE", "Delete"


class OutboxStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    DONE = "DONE", "Done"
    FAILED = "FAILED", "Failed"


class Dispute(models.Model):
    """Single-dispute-per-evaluation learner appeal handled by admins/reviewers."""

    evaluation = models.OneToOneField(
        "evaluation.Evaluation",
        on_delete=models.CASCADE,
        related_name="dispute",
    )
    raised_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="raised_disputes",
    )
    reason_md = models.TextField()
    status = models.CharField(
        max_length=20,
        choices=DisputeStatus.choices,
        default=DisputeStatus.OPEN,
    )
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="resolved_disputes",
    )
    resolution_notes = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "adminops_dispute"
        ordering = ["-created_at"]


class IntegrityFlag(models.Model):
    """Automated similarity, prompt-injection, or judge-spread review flag."""

    attempt = models.ForeignKey(
        "attempts.Attempt",
        on_delete=models.CASCADE,
        related_name="integrity_flags",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="integrity_flags",
    )
    flag_type = models.CharField(max_length=32, choices=FlagType.choices)
    similarity_score = models.DecimalField(max_digits=4, decimal_places=3, null=True, blank=True)
    details_json = models.JSONField(default=dict)
    status = models.CharField(
        max_length=16,
        choices=FlagStatus.choices,
        default=FlagStatus.OPEN,
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_flags",
    )
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "adminops_integrity_flag"
        indexes = [
            models.Index(
                fields=["status", "flag_type", "created_at"],
                name="idx_flag_status",
            ),
        ]


class PromptTemplate(models.Model):
    """Versioned Jinja2 prompt template and strict JSON output schema."""

    name = models.CharField(max_length=32, choices=PromptName.choices)
    version = models.CharField(max_length=32)
    template_text = models.TextField()
    schema_json = models.JSONField(default=dict)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        db_table = "adminops_prompt_template"
        constraints = [
            models.UniqueConstraint(fields=["name", "version"], name="uq_prompt_name_ver"),
        ]


class LlmCallLog(models.Model):
    """Operational telemetry log for LLM & embedding calls."""

    prompt_template = models.ForeignKey(
        PromptTemplate,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="call_logs",
    )
    attempt = models.ForeignKey(
        "attempts.Attempt",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="llm_call_logs",
    )
    purpose = models.CharField(max_length=24)
    model = models.CharField(max_length=80)
    prompt_version = models.CharField(max_length=32, blank=True, default="")
    tokens_in = models.PositiveIntegerField(default=0)
    tokens_out = models.PositiveIntegerField(default=0)
    latency_ms = models.PositiveIntegerField(default=0)
    status = models.CharField(
        max_length=16,
        choices=LlmCallStatus.choices,
        default=LlmCallStatus.SUCCESS,
    )
    error_message = models.TextField(blank=True, default="")
    correlation_id = models.UUIDField(default=uuid.uuid4)
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        db_table = "adminops_llm_call"
        indexes = [
            models.Index(
                fields=["purpose", "status", "created_at"],
                name="idx_llmcall_created",
            ),
        ]


class VectorOutbox(models.Model):
    """Transactional outbox ensuring Qdrant vector sync survives transient outages."""

    collection = models.CharField(max_length=40)
    entity_type = models.CharField(max_length=40)
    entity_id = models.CharField(max_length=64)
    op = models.CharField(max_length=12, choices=OutboxOp.choices, default=OutboxOp.UPSERT)
    payload_json = models.JSONField(default=dict)
    status = models.CharField(
        max_length=12,
        choices=OutboxStatus.choices,
        default=OutboxStatus.PENDING,
    )
    tries = models.PositiveSmallIntegerField(default=0)
    last_error = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    synced_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "adminops_vector_outbox"
        indexes = [
            models.Index(fields=["status", "created_at"], name="idx_outbox_pending"),
        ]


class AuditLog(models.Model):
    """Immutable administrative audit trail for disputes, rules, accommodations, and voids."""

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    action = models.CharField(max_length=80)
    target_type = models.CharField(max_length=50)
    target_id = models.CharField(max_length=64)
    before_json = models.JSONField(null=True, blank=True)
    after_json = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        db_table = "adminops_audit_log"
        indexes = [
            models.Index(
                fields=["target_type", "target_id", "created_at"],
                name="idx_audit_target",
            ),
        ]
