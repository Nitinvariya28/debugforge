"""Achievement catalog and earned learner badges."""

from __future__ import annotations

from django.conf import settings
from django.db import models
from django.utils import timezone


class Achievement(models.Model):
    """Unlockable badge or track completion milestone."""

    slug = models.SlugField(max_length=60, unique=True)
    title = models.CharField(max_length=120)
    description = models.TextField()
    badge_icon = models.CharField(max_length=80, blank=True, default="")
    xp_reward = models.PositiveIntegerField(default=0)
    criteria_json = models.JSONField(default=dict)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "gamification_achievement"
        ordering = ["slug"]

    def __str__(self) -> str:
        return self.title


class UserAchievement(models.Model):
    """Junction table recording badges earned by a learner."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="achievements",
    )
    achievement = models.ForeignKey(
        Achievement,
        on_delete=models.PROTECT,
        related_name="earned_by",
    )
    attempt = models.ForeignKey(
        "attempts.Attempt",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="unlocked_achievements",
    )
    earned_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        db_table = "gamification_user_achievement"
        constraints = [
            models.UniqueConstraint(
                fields=["user", "achievement"],
                name="uq_user_achievement",
            ),
        ]
