"""Tests for curriculum, content_bank, and demo data seeders."""

from __future__ import annotations

import zipfile

import pytest
from django.core.management import call_command

from apps.accounts.models import User
from apps.adminops.models import Dispute, IntegrityFlag, PromptTemplate, VectorOutbox
from apps.attempts.models import Attempt
from apps.catalog.models import Track
from apps.curriculum.models import Level, Rubric, RuleConfig
from apps.evaluation.models import Evaluation
from apps.gamification.models import Achievement
from apps.llmcases.models import LlmCase
from apps.projectbank.models import LargeProject, ProjectBrief, ReferenceFinding


@pytest.mark.django_db
def test_seeders_run_cleanly_and_are_idempotent(tmp_path, settings):
    settings.LOCAL_STORAGE_ROOT = tmp_path

    call_command("seed_curriculum")
    call_command("import_content_bank")
    call_command("seed_demo_data")

    first_counts = (
        Track.objects.count(),
        Level.objects.count(),
        Rubric.objects.count(),
        RuleConfig.objects.count(),
        Achievement.objects.count(),
        PromptTemplate.objects.count(),
        LargeProject.objects.count(),
        ProjectBrief.objects.count(),
        ReferenceFinding.objects.filter(project__isnull=False).count(),
        User.objects.count(),
        LlmCase.objects.count(),
        Attempt.objects.count(),
        Evaluation.objects.count(),
        Dispute.objects.count(),
        IntegrityFlag.objects.count(),
        VectorOutbox.objects.filter(collection="reference_findings").count(),
    )

    assert first_counts == (25, 306, 4, 12, 5, 4, 4, 13, 100, 4, 4, 6, 5, 1, 1, 100)
    chunk_count_first = VectorOutbox.objects.filter(collection="project_chunks").count()
    assert chunk_count_first >= 100

    # Second invocation must not duplicate any rows
    call_command("seed_curriculum")
    call_command("import_content_bank")
    call_command("seed_demo_data")

    second_counts = (
        Track.objects.count(),
        Level.objects.count(),
        Rubric.objects.count(),
        RuleConfig.objects.count(),
        Achievement.objects.count(),
        PromptTemplate.objects.count(),
        LargeProject.objects.count(),
        ProjectBrief.objects.count(),
        ReferenceFinding.objects.filter(project__isnull=False).count(),
        User.objects.count(),
        LlmCase.objects.count(),
        Attempt.objects.count(),
        Evaluation.objects.count(),
        Dispute.objects.count(),
        IntegrityFlag.objects.count(),
        VectorOutbox.objects.filter(collection="reference_findings").count(),
    )

    assert second_counts == first_counts
    assert VectorOutbox.objects.filter(collection="project_chunks").count() == chunk_count_first

    for proj in LargeProject.objects.all():
        zip_path = tmp_path / proj.storage_key
        assert zip_path.exists()
        with zipfile.ZipFile(zip_path) as zf:
            names = zf.namelist()
            assert not any(n.startswith("solution/") or "reference_findings" in n for n in names)
