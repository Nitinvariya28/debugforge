"""Evaluation records, raw Judge runs, and per-finding match credits."""

from __future__ import annotations

from decimal import Decimal

from django.db import models
from django.utils import timezone


class EvaluationStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    COMPLETED = "COMPLETED", "Completed"
    FAILED = "FAILED", "Failed"
    OVERRIDDEN = "OVERRIDDEN", "Admin Overridden"


class Evaluation(models.Model):
    """Authoritative pure-Python score breakdown for a Submission."""

    submission = models.OneToOneField(
        "attempts.Submission",
        on_delete=models.CASCADE,
        related_name="evaluation",
    )
    rubric = models.ForeignKey(
        "curriculum.Rubric",
        on_delete=models.PROTECT,
        related_name="evaluations",
    )
    rubric_version = models.PositiveIntegerField(default=1)
    criteria_json = models.JSONField(default=dict)
    total_score = models.DecimalField(max_digits=5, decimal_places=1, default=Decimal("0.0"))
    passed = models.BooleanField(default=False)
    gate_applied = models.BooleanField(default=False)
    spread_marks = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    feedback_json = models.JSONField(default=dict)
    status = models.CharField(
        max_length=16,
        choices=EvaluationStatus.choices,
        default=EvaluationStatus.PENDING,
    )
    evaluated_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "evaluation_evaluation"


class EvaluationRun(models.Model):
    """Individual LLM Judge execution (1 or 3 runs for median aggregation)."""

    evaluation = models.ForeignKey(
        Evaluation,
        on_delete=models.CASCADE,
        related_name="runs",
    )
    run_no = models.PositiveSmallIntegerField()
    model = models.CharField(max_length=80)
    prompt_version = models.CharField(max_length=32)
    raw_json = models.JSONField(default=dict)
    tokens_in = models.PositiveIntegerField(default=0)
    tokens_out = models.PositiveIntegerField(default=0)
    latency_ms = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        db_table = "evaluation_evaluation_run"
        constraints = [
            models.UniqueConstraint(fields=["evaluation", "run_no"], name="uq_evalrun_no"),
        ]


class FindingMatch(models.Model):
    """Matched reference finding credit (0.00, 0.50, or 1.00) per evaluation."""

    evaluation = models.ForeignKey(
        Evaluation,
        on_delete=models.CASCADE,
        related_name="finding_matches",
    )
    reference_finding = models.ForeignKey(
        "projectbank.ReferenceFinding",
        on_delete=models.PROTECT,
        related_name="evaluation_matches",
    )
    credit = models.DecimalField(max_digits=3, decimal_places=2, default=Decimal("0.00"))
    quote = models.TextField(blank=True, default="")
    reasoning = models.TextField(blank=True, default="")

    class Meta:
        db_table = "evaluation_finding_match"
        constraints = [
            models.UniqueConstraint(
                fields=["evaluation", "reference_finding"],
                name="uq_finding_match",
            ),
        ]
