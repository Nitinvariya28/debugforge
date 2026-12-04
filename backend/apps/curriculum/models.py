"""Curriculum levels, rubrics, and versioned rule configuration."""

from __future__ import annotations

from django.conf import settings
from django.db import models
from django.utils import timezone


class LevelStage(models.TextChoices):
    FOUNDATION = "FOUNDATION", "Foundation"
    INTERMEDIATE = "INTERMEDIATE", "Intermediate"
    LARGE_PROJECT = "LARGE_PROJECT", "Large Project"
    MASTER = "MASTER", "Master"


class CaseSource(models.TextChoices):
    LLM = "LLM", "Dynamic LLM"
    PROJECT_BANK = "PROJECT_BANK", "Large Project Bank"
    MASTER_PROJECT = "MASTER_PROJECT", "Master Project"


class Rubric(models.Model):
    """Versioned grading rubric defining weights, limits, and pass mark."""

    code = models.CharField(max_length=40, unique=True)
    version = models.PositiveIntegerField(default=1)
    name = models.CharField(max_length=120)
    max_words = models.PositiveIntegerField()
    max_finding_blocks = models.PositiveSmallIntegerField()
    pass_mark = models.DecimalField(max_digits=4, decimal_places=1)
    weights_json = models.JSONField(default=dict)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        db_table = "curriculum_rubric"
        ordering = ["code", "-version"]

    def __str__(self) -> str:
        return f"{self.code} (v{self.version})"


class Level(models.Model):
    """Level definition scoped dynamically to a track's total_levels."""

    track = models.ForeignKey(
        "catalog.Track",
        on_delete=models.CASCADE,
        related_name="levels",
    )
    rubric = models.ForeignKey(
        Rubric,
        on_delete=models.PROTECT,
        related_name="levels",
    )
    number = models.PositiveSmallIntegerField()
    stage = models.CharField(max_length=20, choices=LevelStage.choices)
    title = models.CharField(max_length=150)
    time_limit_seconds = models.PositiveIntegerField()
    pass_mark_override = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)
    case_source = models.CharField(max_length=20, choices=CaseSource.choices)
    objective = models.TextField(blank=True, default="")
    allowed_categories_json = models.JSONField(default=list, blank=True)
    requires_ambiguity = models.BooleanField(default=False)
    requires_chains = models.BooleanField(default=False)

    class Meta:
        db_table = "curriculum_level"
        ordering = ["track", "number"]
        constraints = [
            models.UniqueConstraint(fields=["track", "number"], name="uq_level_track_num"),
        ]

    def __str__(self) -> str:
        return f"{self.track.slug} L{self.number}"


class RuleConfig(models.Model):
    """Versioned rule parameters replacing hardcoded thresholds."""

    key = models.CharField(max_length=80)
    version = models.PositiveIntegerField(default=1)
    value_json = models.JSONField()
    description = models.CharField(max_length=255, blank=True, default="")
    active_from = models.DateTimeField(default=timezone.now)
    is_active = models.BooleanField(default=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="updated_rule_configs",
    )

    class Meta:
        db_table = "curriculum_rule_config"
        ordering = ["key", "-version"]
        constraints = [
            models.UniqueConstraint(fields=["key", "version"], name="uq_rule_key_ver"),
        ]
        indexes = [
            models.Index(fields=["key", "is_active"], name="idx_rule_key_active"),
        ]

    def __str__(self) -> str:
        return f"{self.key} v{self.version}"
