"""Attempt lifecycle, draft autosave, submissions, hints, and ZIP downloads."""

from __future__ import annotations

import uuid
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone


class AttemptCaseKind(models.TextChoices):
    LLM_CASE = "LLM_CASE", "LLM Case"
    PROJECT_BANK = "PROJECT_BANK", "Project Bank"
    MASTER_PROJECT = "MASTER_PROJECT", "Master Project"


class AttemptStatus(models.TextChoices):
    PREPARING = "PREPARING", "Preparing"
    ACTIVE = "ACTIVE", "Active"
    SUBMITTED = "SUBMITTED", "Submitted"
    EVALUATING = "EVALUATING", "Evaluating"
    EVALUATED = "EVALUATED", "Evaluated"
    EVAL_ERROR = "EVAL_ERROR", "Evaluation Error"
    VOIDED = "VOIDED", "Voided"


class SubmitReason(models.TextChoices):
    MANUAL = "MANUAL", "Manual"
    GRACE = "GRACE", "Grace Period"
    TIMEOUT = "TIMEOUT", "Server Timeout"


class SubmissionSource(models.TextChoices):
    FORM = "FORM", "Web Form"
    UPLOAD = "UPLOAD", "Template Upload"


class Attempt(models.Model):
    """Authoritative server-timed challenge attempt with non-guessable UUID."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="attempts",
    )
    track = models.ForeignKey(
        "catalog.Track",
        on_delete=models.PROTECT,
        related_name="attempts",
    )
    level = models.ForeignKey(
        "curriculum.Level",
        on_delete=models.PROTECT,
        related_name="attempts",
    )
    attempt_no = models.PositiveIntegerField()
    case_kind = models.CharField(max_length=20, choices=AttemptCaseKind.choices)
    llm_case = models.ForeignKey(
        "llmcases.LlmCase",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="attempts",
    )
    assignment = models.ForeignKey(
        "projectbank.ProjectAssignment",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="attempts",
    )
    status = models.CharField(
        max_length=16,
        choices=AttemptStatus.choices,
        default=AttemptStatus.PREPARING,
    )
    active_lock_key = models.CharField(
        max_length=64,
        unique=True,
        null=True,
        blank=True,
        help_text='Set to "{user_id}:{track_id}" while active; NULL once terminal.',
    )
    started_at = models.DateTimeField(null=True, blank=True)
    deadline_at = models.DateTimeField(null=True, blank=True)
    first_download_at = models.DateTimeField(null=True, blank=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    submit_reason = models.CharField(
        max_length=16,
        choices=SubmitReason.choices,
        null=True,
        blank=True,
    )
    time_limit_seconds = models.PositiveIntegerField()
    multiplier_applied = models.DecimalField(
        max_digits=3,
        decimal_places=2,
        default=Decimal("1.00"),
    )
    counted = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        db_table = "attempts_attempt"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "track", "level", "attempt_no"],
                name="uq_attempt_seq",
            ),
        ]
        indexes = [
            models.Index(
                fields=["user", "track", "level", "counted", "created_at"],
                name="idx_attempt_caps",
            ),
        ]

    def __str__(self) -> str:
        return f"Attempt {self.id} ({self.status})"


class ReportDraft(models.Model):
    """Optimistic-locked report autosave draft belonging to an attempt."""

    attempt = models.OneToOneField(
        Attempt,
        on_delete=models.CASCADE,
        related_name="draft",
    )
    content_json = models.JSONField(default=dict)
    word_count = models.PositiveIntegerField(default=0)
    version = models.PositiveIntegerField(default=1)
    saved_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "attempts_report_draft"


class Submission(models.Model):
    """Immutable final learner report submitted for evaluation."""

    attempt = models.OneToOneField(
        Attempt,
        on_delete=models.CASCADE,
        related_name="submission",
    )
    source = models.CharField(
        max_length=12,
        choices=SubmissionSource.choices,
        default=SubmissionSource.FORM,
    )
    content_json = models.JSONField(default=dict)
    upload_key = models.CharField(max_length=255, null=True, blank=True)
    word_count = models.PositiveIntegerField(default=0)
    submitted_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "attempts_submission"


class HintUsage(models.Model):
    """Recorded L1-L10 hint requests with XP penalty percentage."""

    attempt = models.ForeignKey(
        Attempt,
        on_delete=models.CASCADE,
        related_name="hints",
    )
    hint_number = models.PositiveSmallIntegerField()
    prompt_question = models.TextField(blank=True, default="")
    hint_text = models.TextField()
    xp_penalty_pct = models.PositiveSmallIntegerField(default=10)
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        db_table = "attempts_hint_usage"
        constraints = [
            models.UniqueConstraint(
                fields=["attempt", "hint_number"],
                name="uq_hint_attempt_num",
            ),
        ]


class DownloadEvent(models.Model):
    """Audit trail for on-demand watermarked L11-L15 project ZIP downloads."""

    attempt = models.ForeignKey(
        Attempt,
        on_delete=models.CASCADE,
        related_name="download_events",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="download_events",
    )
    watermark_hash = models.CharField(max_length=64)
    ip_hash = models.CharField(max_length=64, blank=True, default="")
    downloaded_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        db_table = "attempts_download_event"
        indexes = [
            models.Index(fields=["attempt", "downloaded_at"], name="idx_download_attempt"),
        ]
