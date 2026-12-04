"""Learner track/level progression state and immutable XP ledger."""

from __future__ import annotations

from django.conf import settings
from django.db import models
from django.utils import timezone


class ProgressState(models.TextChoices):
    LOCKED = "LOCKED", "Locked"
    AVAILABLE = "AVAILABLE", "Available"
    IN_PROGRESS = "IN_PROGRESS", "In Progress"
    PASSED = "PASSED", "Passed"


class XpReason(models.TextChoices):
    LEVEL_PASS = "LEVEL_PASS", "Level Pass"
    FIRST_TRY_BONUS = "FIRST_TRY_BONUS", "First-Try Bonus"
    ACHIEVEMENT = "ACHIEVEMENT", "Achievement Reward"
    ADMIN_ADJUST = "ADMIN_ADJUST", "Admin Adjustment"
    VOID_REVERSAL = "VOID_REVERSAL", "Void Reversal"


class LevelProgress(models.Model):
    """Per-user per-level state machine, fail streak, and cooldown timestamp."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="level_progress",
    )
    track = models.ForeignKey(
        "catalog.Track",
        on_delete=models.CASCADE,
        related_name="learner_progress",
    )
    level = models.ForeignKey(
        "curriculum.Level",
        on_delete=models.CASCADE,
        related_name="learner_progress",
    )
    state = models.CharField(
        max_length=16,
        choices=ProgressState.choices,
        default=ProgressState.LOCKED,
    )
    best_score = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    consecutive_fails = models.PositiveIntegerField(default=0)
    passed_attempt = models.ForeignKey(
        "attempts.Attempt",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="passed_progress_entries",
    )
    locked_until = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "progression_level_progress"
        constraints = [
            models.UniqueConstraint(
                fields=["user", "track", "level"],
                name="uq_progress_user_track_lvl",
            ),
        ]

    def __str__(self) -> str:
        return f"Progress(u={self.user_id}, {self.track.slug} L{self.level.number}: {self.state})"


class XpLedger(models.Model):
    """Append-only XP credit/reversal audit log."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="xp_entries",
    )
    attempt = models.ForeignKey(
        "attempts.Attempt",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="xp_entries",
    )
    amount = models.IntegerField()
    reason = models.CharField(max_length=32, choices=XpReason.choices)
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        db_table = "progression_xp_ledger"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "created_at"], name="idx_xp_user_created"),
        ]
