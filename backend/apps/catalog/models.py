"""Track catalog models."""

from __future__ import annotations

from django.db import models
from django.utils import timezone


class TrackFamily(models.TextChoices):
    LANGUAGE = "LANGUAGE", "Language"
    DATABASE = "DATABASE", "Database"
    FRONTEND = "FRONTEND", "Frontend"
    FRAMEWORK = "FRAMEWORK", "Framework"
    STACK = "STACK", "Stack"


class TrackType(models.TextChoices):
    LANGUAGE = "LANGUAGE", "Language"
    DATABASE = "DATABASE", "Database"
    FRONTEND = "FRONTEND", "Frontend"
    FRAMEWORK = "FRAMEWORK", "Framework"
    COMBINED_STACK = "COMBINED_STACK", "Combined Stack"


class Track(models.Model):
    """Individual technology or combined-stack learning track."""

    slug = models.SlugField(max_length=50, unique=True)
    name = models.CharField(max_length=120)
    family = models.CharField(max_length=24, choices=TrackFamily.choices)
    track_type = models.CharField(max_length=24, choices=TrackType.choices)
    total_levels = models.PositiveSmallIntegerField()
    prerequisites_json = models.JSONField(default=list, blank=True)
    description = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True)
    projects_eligible_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        db_table = "catalog_track"
        ordering = ["slug"]

    def __str__(self) -> str:
        return f"{self.slug} ({self.total_levels}L)"
