"""Integration tests verifying all 31 domain models, constraints, and InnoDB behavior in MySQL 8."""

from __future__ import annotations

from decimal import Decimal
import uuid

import pytest
from django.db import IntegrityError, connection, transaction
from django.db.utils import OperationalError

from apps.accounts.models import Profile, TimeAccommodation, User
from apps.adminops.models import AuditLog, Dispute, IntegrityFlag, LlmCallLog, PromptTemplate, VectorOutbox
from apps.attempts.models import Attempt, AttemptCaseKind, AttemptStatus, DownloadEvent, HintUsage, ReportDraft, Submission
from apps.catalog.models import Track, TrackFamily, TrackType
from apps.curriculum.models import CaseSource, Level, LevelStage, Rubric, RuleConfig
from apps.evaluation.models import Evaluation, EvaluationRun, FindingMatch
from apps.gamification.models import Achievement, UserAchievement
from apps.llmcases.models import LlmCase, LlmCaseStatus, ServedCase
from apps.progression.models import LevelProgress, ProgressState, XpLedger, XpReason
from apps.projectbank.models import (
    FindingOwnerType,
    FindingSeverity,
    LargeProject,
    ProjectAssignment,
    ProjectBrief,
    ProjectStatus,
    ReferenceFinding,
)


EXPECTED_TABLES = {
    "accounts_user",
    "accounts_profile",
    "accounts_time_accommodation",
    "catalog_track",
    "curriculum_rubric",
    "curriculum_level",
    "curriculum_rule_config",
    "llmcases_llm_case",
    "llmcases_served_case",
    "projectbank_large_project",
    "projectbank_project_brief",
    "projectbank_reference_finding",
    "projectbank_project_assignment",
    "attempts_attempt",
    "attempts_report_draft",
    "attempts_submission",
    "attempts_hint_usage",
    "attempts_download_event",
    "evaluation_evaluation",
    "evaluation_evaluation_run",
    "evaluation_finding_match",
    "progression_level_progress",
    "progression_xp_ledger",
    "gamification_achievement",
    "gamification_user_achievement",
    "adminops_dispute",
    "adminops_integrity_flag",
    "adminops_prompt_template",
    "adminops_llm_call",
    "adminops_vector_outbox",
    "adminops_audit_log",
}


@pytest.mark.django_db
def test_all_31_tables_exist_in_innodb_utf8mb4():
    assert len(EXPECTED_TABLES) == 31
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT table_name, engine, table_collation
            FROM information_schema.tables
            WHERE table_schema = DATABASE()
            """
        )
        rows = {name: (engine, coll) for name, engine, coll in cursor.fetchall()}

    missing = EXPECTED_TABLES - set(rows)
    assert not missing, f"Missing expected tables: {missing}"
    for table in EXPECTED_TABLES:
        engine, coll = rows[table]
        assert engine == "InnoDB"
        assert coll.startswith("utf8mb4")


@pytest.mark.django_db
def test_user_argon2_hashing_and_profile_accommodation():
    user = User.objects.create_user(email="Learner@Example.com", password="StrongPass!123")
    assert user.email == "learner@example.com"
    assert user.password.startswith("argon2$")

    track = Track.objects.create(
        slug="python",
        name="Python",
        family=TrackFamily.LANGUAGE,
        track_type=TrackType.LANGUAGE,
        total_levels=10,
    )
    profile = Profile.objects.create(user=user, display_name="Learner", preferred_track=track)
    accomm = TimeAccommodation.objects.create(
        user=user,
        multiplier=Decimal("1.50"),
        reason="Verified accessibility support",
        granted_by=user,
    )
    assert profile.preferred_track == track
    assert accomm.multiplier == Decimal("1.50")


@pytest.mark.django_db
def test_curriculum_level_uniqueness_and_rule_config():
    track = Track.objects.create(
        slug="django",
        name="Django",
        family=TrackFamily.FRAMEWORK,
        track_type=TrackType.FRAMEWORK,
        total_levels=12,
    )
    rubric = Rubric.objects.create(
        code="L1_10_V1",
        version=1,
        name="Standard L1-10",
        max_words=700,
        max_finding_blocks=3,
        pass_mark=Decimal("90.0"),
        weights_json={"coverage": 25},
    )
    Level.objects.create(
        track=track,
        rubric=rubric,
        number=1,
        stage=LevelStage.FOUNDATION,
        title="Level 1",
        time_limit_seconds=1800,
        case_source=CaseSource.LLM,
    )
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            Level.objects.create(
                track=track,
                rubric=rubric,
                number=1,
                stage=LevelStage.FOUNDATION,
                title="Duplicate Level 1",
                time_limit_seconds=1800,
                case_source=CaseSource.LLM,
            )

    cfg = RuleConfig.objects.create(key="grace_seconds", version=1, value_json={"seconds": 120})
    assert cfg.value_json["seconds"] == 120


@pytest.mark.django_db
def test_reference_finding_xor_owner_constraint():
    track = Track.objects.create(
        slug="mysql",
        name="MySQL",
        family=TrackFamily.DATABASE,
        track_type=TrackType.DATABASE,
        total_levels=10,
    )
    rubric = Rubric.objects.create(
        code="L11_14_V1",
        version=1,
        name="Project Bank",
        max_words=8000,
        max_finding_blocks=40,
        pass_mark=Decimal("90.0"),
    )
    level = Level.objects.create(
        track=track,
        rubric=rubric,
        number=1,
        stage=LevelStage.FOUNDATION,
        title="L1",
        time_limit_seconds=1800,
        case_source=CaseSource.LLM,
    )
    case = LlmCase.objects.create(
        track=track,
        level=level,
        scenario_md="Scenario",
        learner_task_md="Task",
        reference_solution_md="Ref",
        status=LlmCaseStatus.ACTIVE,
    )
    proj = LargeProject.objects.create(
        code="LP-01",
        version=1,
        folder_id="LP01_library_portal_py-django-mysql_v1",
        title="Library Portal",
        time_limit_hours=Decimal("5.0"),
        pass_mark=Decimal("90.0"),
        storage_key="projects/LP-01/v1/source.zip",
        checksum="a" * 64,
        status=ProjectStatus.VALIDATED,
    )

    with pytest.raises((IntegrityError, OperationalError)), transaction.atomic():
        ReferenceFinding.objects.create(
            owner_type=FindingOwnerType.PROJECT,
            project=None,
            llm_case=None,
            finding_key="BAD-F01",
            title="Missing owner",
            category="security_privacy",
            severity=FindingSeverity.HIGH,
            weight=3,
            root_cause_md="Missing",
            accepted_fixes_md="Fix",
        )

    with pytest.raises((IntegrityError, OperationalError)), transaction.atomic():
        ReferenceFinding.objects.create(
            owner_type=FindingOwnerType.PROJECT,
            project=proj,
            llm_case=case,
            finding_key="BAD-F02",
            title="Both owners",
            category="security_privacy",
            severity=FindingSeverity.HIGH,
            weight=3,
            root_cause_md="Both",
            accepted_fixes_md="Fix",
        )

    rf = ReferenceFinding.objects.create(
        owner_type=FindingOwnerType.PROJECT,
        project=proj,
        finding_key="LP01-F01",
        title="IDOR on cancel_loan",
        category="security_privacy",
        severity=FindingSeverity.CRITICAL,
        weight=5,
        root_cause_md="Missing owner check",
        accepted_fixes_md="Check user",
    )
    assert rf.pk is not None


@pytest.mark.django_db
def test_attempt_active_lock_null_behavior_and_full_pipeline_models():
    user = User.objects.create_user(email="dev@example.com", password="Password!123")
    track = Track.objects.create(
        slug="cs-09",
        name="React + DRF + MySQL",
        family=TrackFamily.STACK,
        track_type=TrackType.COMBINED_STACK,
        total_levels=15,
    )
    rubric = Rubric.objects.create(
        code="L15_V1",
        version=1,
        name="Master L15",
        max_words=12000,
        max_finding_blocks=60,
        pass_mark=Decimal("85.0"),
    )
    level = Level.objects.create(
        track=track,
        rubric=rubric,
        number=15,
        stage=LevelStage.MASTER,
        title="Master Capstone",
        time_limit_seconds=36000,
        case_source=CaseSource.MASTER_PROJECT,
        requires_ambiguity=True,
        requires_chains=True,
    )
    proj = LargeProject.objects.create(
        code="MASTER-01",
        version=1,
        folder_id="M01_elearning_master_react-drf-mysql_v1",
        title="End-to-End E-Learning",
        is_master=True,
        time_limit_hours=Decimal("10.0"),
        pass_mark=Decimal("85.0"),
        storage_key="projects/MASTER-01/v1/source.zip",
        checksum="b" * 64,
        status=ProjectStatus.VALIDATED,
    )
    ProjectBrief.objects.create(
        project=proj,
        level_number=15,
        brief_md="Master brief",
        report_template_md="Template",
    )
    rf = ReferenceFinding.objects.create(
        owner_type=FindingOwnerType.PROJECT,
        project=proj,
        finding_key="M01-F01",
        title="Cross-tenant RAG leak",
        category="security_privacy",
        severity=FindingSeverity.CRITICAL,
        weight=5,
        root_cause_md="Missing org filter",
        accepted_fixes_md="Filter by org_id",
    )
    assign1 = ProjectAssignment.objects.create(user=user, project=proj, brief_level=15, cycle_no=1)
    # Pool-reset cycle_no=2 must succeed while keeping assign1 history intact
    assign2 = ProjectAssignment.objects.create(user=user, project=proj, brief_level=15, cycle_no=2)
    assert assign1.pk != assign2.pk

    lock_key = f"{user.id}:{track.id}"
    a1 = Attempt.objects.create(
        user=user,
        track=track,
        level=level,
        attempt_no=1,
        case_kind=AttemptCaseKind.MASTER_PROJECT,
        assignment=assign1,
        status=AttemptStatus.ACTIVE,
        active_lock_key=lock_key,
        time_limit_seconds=36000,
    )
    assert isinstance(a1.id, uuid.UUID)

    # Second concurrent active attempt on same track must fail on active_lock_key
    with pytest.raises(IntegrityError), transaction.atomic():
        Attempt.objects.create(
            user=user,
            track=track,
            level=level,
            attempt_no=2,
            case_kind=AttemptCaseKind.MASTER_PROJECT,
            assignment=assign2,
            status=AttemptStatus.ACTIVE,
            active_lock_key=lock_key,
            time_limit_seconds=36000,
        )

    # Clearing lock allows multiple finished NULL attempts
    a1.status = AttemptStatus.EVALUATED
    a1.active_lock_key = None
    a1.save(update_fields=["status", "active_lock_key"])

    a2 = Attempt.objects.create(
        user=user,
        track=track,
        level=level,
        attempt_no=2,
        case_kind=AttemptCaseKind.MASTER_PROJECT,
        assignment=assign2,
        status=AttemptStatus.EVALUATED,
        active_lock_key=None,
        time_limit_seconds=36000,
    )
    assert a2.active_lock_key is None

    # Full child graph + locks
    ReportDraft.objects.create(attempt=a1, content_json={"summary": "Draft"}, word_count=10, version=1)
    sub = Submission.objects.create(attempt=a1, content_json={"summary": "Final"}, word_count=10)
    HintUsage.objects.create(attempt=a1, hint_number=1, hint_text="Check retriever")
    DownloadEvent.objects.create(attempt=a1, user=user, watermark_hash="c" * 64)

    ev = Evaluation.objects.create(
        submission=sub,
        rubric=rubric,
        total_score=Decimal("92.5"),
        passed=True,
        gate_applied=False,
    )
    EvaluationRun.objects.create(evaluation=ev, run_no=1, model="gemini-flash", prompt_version="v1")
    FindingMatch.objects.create(evaluation=ev, reference_finding=rf, credit=Decimal("1.00"))

    with transaction.atomic():
        prog = LevelProgress.objects.create(
            user=user,
            track=track,
            level=level,
            state=ProgressState.AVAILABLE,
        )
        locked = LevelProgress.objects.select_for_update().get(pk=prog.pk)
        locked.state = ProgressState.PASSED
        locked.best_score = Decimal("92.5")
        locked.passed_attempt = a1
        locked.save()

    XpLedger.objects.create(user=user, attempt=a1, amount=1875, reason=XpReason.LEVEL_PASS)
    ach = Achievement.objects.create(slug="master-cleared", title="Master Cleared", description="Pass L15")
    UserAchievement.objects.create(user=user, achievement=ach, attempt=a1)

    Dispute.objects.create(evaluation=ev, raised_by=user, reason_md="Check score")
    with pytest.raises(IntegrityError), transaction.atomic():
        Dispute.objects.create(evaluation=ev, raised_by=user, reason_md="Second dispute")

    IntegrityFlag.objects.create(attempt=a1, user=user, flag_type="JUDGE_SPREAD")
    tpl = PromptTemplate.objects.create(name="JUDGE", version="v1", template_text="Prompt")
    LlmCallLog.objects.create(prompt_template=tpl, attempt=a1, purpose="JUDGE", model="gemini-flash")
    VectorOutbox.objects.create(collection="user_reports", entity_type="Submission", entity_id=str(sub.id))
    AuditLog.objects.create(actor=user, action="VERIFY", target_type="Attempt", target_id=str(a1.id))

    case = LlmCase.objects.create(
        track=track,
        level=level,
        scenario_md="S",
        learner_task_md="T",
        reference_solution_md="R",
    )
    ServedCase.objects.create(user=user, llm_case=case, first_attempt_id=a1.id)
    with pytest.raises(IntegrityError), transaction.atomic():
        ServedCase.objects.create(user=user, llm_case=case)
