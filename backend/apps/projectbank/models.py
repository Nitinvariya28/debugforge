"""Level 11-15 Large-Project Bank, briefs, reference findings, and assignments."""

from __future__ import annotations

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone


class ProjectStatus(models.TextChoices):
    DRAFT = "DRAFT", "Draft"
    VALIDATED = "VALIDATED", "Validated"
    FROZEN = "FROZEN", "Frozen"
    ARCHIVED = "ARCHIVED", "Archived"


class FindingOwnerType(models.TextChoices):
    PROJECT = "PROJECT", "Large Project"
    LLM_CASE = "LLM_CASE", "LLM Case"


class FindingSeverity(models.TextChoices):
    CRITICAL = "Critical", "Critical"
    HIGH = "High", "High"
    MEDIUM = "Medium", "Medium"
    LOW = "Low", "Low"


class LargeProject(models.Model):
    """Imported versioned Level 11-15 challenge codebase."""

    code = models.CharField(max_length=24)
    version = models.PositiveIntegerField(default=1)
    folder_id = models.CharField(max_length=120, unique=True)
    title = models.CharField(max_length=160)
    is_master = models.BooleanField(default=False)
    tech_tags_json = models.JSONField(default=list)
    eligible_tracks_json = models.JSONField(default=list)
    stack_slugs_json = models.JSONField(default=list)
    framework_levels_json = models.JSONField(default=dict, blank=True)
    time_limit_hours = models.DecimalField(max_digits=4, decimal_places=1)
    pass_mark = models.DecimalField(max_digits=4, decimal_places=1)
    storage_key = models.CharField(max_length=255)
    checksum = models.CharField(max_length=64)
    manifest_json = models.JSONField(default=dict)
    finding_chains_json = models.JSONField(default=list, blank=True)
    status = models.CharField(
        max_length=16,
        choices=ProjectStatus.choices,
        default=ProjectStatus.DRAFT,
    )
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        db_table = "projectbank_large_project"
        ordering = ["code", "-version"]
        constraints = [
            models.UniqueConstraint(fields=["code", "version"], name="uq_project_code_ver"),
        ]

    def __str__(self) -> str:
        return f"{self.code} v{self.version}"


class ProjectBrief(models.Model):
    """Mission brief & template per supported brief level (L11-L15)."""

    project = models.ForeignKey(
        LargeProject,
        on_delete=models.CASCADE,
        related_name="briefs",
    )
    level_number = models.PositiveSmallIntegerField()
    brief_md = models.TextField()
    report_template_md = models.TextField()
    time_limit_override_seconds = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        db_table = "projectbank_project_brief"
        ordering = ["project", "level_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["project", "level_number"],
                name="uq_brief_proj_level",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.project.code} L{self.level_number}"


class ReferenceFinding(models.Model):
    """Canonical grading reference finding for either a LargeProject or LlmCase."""

    owner_type = models.CharField(max_length=16, choices=FindingOwnerType.choices)
    project = models.ForeignKey(
        LargeProject,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="reference_findings",
    )
    llm_case = models.ForeignKey(
        "llmcases.LlmCase",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="reference_findings",
    )
    finding_key = models.CharField(max_length=32)
    brief_levels_json = models.JSONField(default=list)
    track_scope_json = models.JSONField(default=list)
    title = models.CharField(max_length=255)
    category = models.CharField(max_length=40)
    severity = models.CharField(max_length=16, choices=FindingSeverity.choices)
    weight = models.PositiveSmallIntegerField()
    evidence_json = models.JSONField(default=dict)
    root_cause_md = models.TextField()
    accepted_fixes_md = models.TextField()
    is_ambiguity_item = models.BooleanField(default=False)
    acceptable_hypotheses_json = models.JSONField(default=list, blank=True)

    class Meta:
        db_table = "projectbank_reference_finding"
        ordering = ["finding_key"]
        constraints = [
            models.UniqueConstraint(
                fields=["project", "finding_key"],
                name="uq_rf_project",
            ),
            models.UniqueConstraint(
                fields=["llm_case", "finding_key"],
                name="uq_rf_case",
            ),
            models.CheckConstraint(
                condition=(
                    Q(project__isnull=False, llm_case__isnull=True)
                    | Q(project__isnull=True, llm_case__isnull=False)
                ),
                name="chk_rf_exactly_one_owner",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.finding_key} ({self.severity})"


class ProjectAssignment(models.Model):
    """Tracks learner-to-project brief assignments to enforce no-repeat rotation."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="project_assignments",
    )
    project = models.ForeignKey(
        LargeProject,
        on_delete=models.PROTECT,
        related_name="assignments",
    )
    brief_level = models.PositiveSmallIntegerField()
    cycle_no = models.PositiveIntegerField(default=1)
    assigned_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        db_table = "projectbank_project_assignment"
        constraints = [
            models.UniqueConstraint(
                fields=["user", "project", "brief_level", "cycle_no"],
                name="uq_assign_user_proj_brief_cycle",
            ),
        ]

    def __str__(self) -> str:
        return f"Assign(u={self.user_id}, {self.project.code}, L{self.brief_level}, c{self.cycle_no})"
