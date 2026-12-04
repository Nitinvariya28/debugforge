"""Management command to seed realistic demo users, LLM cases, attempts, evaluations, and ops logs."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
import hashlib
import uuid

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import Profile, TimeAccommodation, User, UserRole
from apps.adminops.models import (
    AuditLog,
    Dispute,
    DisputeStatus,
    FlagStatus,
    FlagType,
    IntegrityFlag,
    LlmCallLog,
    LlmCallStatus,
    PromptName,
    PromptTemplate,
)
from apps.attempts.models import (
    Attempt,
    AttemptCaseKind,
    AttemptStatus,
    DownloadEvent,
    HintUsage,
    ReportDraft,
    Submission,
    SubmissionSource,
    SubmitReason,
)
from apps.catalog.models import Track
from apps.curriculum.models import Level, Rubric
from apps.evaluation.models import Evaluation, EvaluationRun, EvaluationStatus, FindingMatch
from apps.gamification.models import Achievement, UserAchievement
from apps.llmcases.models import LlmCase, LlmCaseStatus, ServedCase
from apps.progression.models import LevelProgress, ProgressState, XpLedger, XpReason
from apps.projectbank.models import (
    FindingOwnerType,
    FindingSeverity,
    LargeProject,
    ProjectAssignment,
    ReferenceFinding,
)

DEMO_PASSWORD = "DebugForge!Demo2026"

LLM_CASE_FIXTURES = [
    {
        "track_slug": "python",
        "level_num": 4,
        "status": LlmCaseStatus.ACTIVE,
        "scenario_md": "An internal invoice exporter skips duplicate checks when retries occur concurrently.",
        "learner_task_md": "Audit `export_batch.py` and report concurrency and exception-handling defects.",
        "evidence_json": [
            {
                "path": "export_batch.py",
                "language": "python",
                "content": "def mark_exported(batch_id):\n    try:\n        save_row(batch_id)\n    except Exception:\n        pass\n",
            }
        ],
        "reference_solution_md": "Swallowed `Exception` masks DB failures and misses atomic idempotency.",
        "fingerprint_json": {"domain": "billing", "classes": ["reliability_errors"], "pattern": "swallowed_exc"},
        "findings": [
            (
                "PY04-F01",
                "Silent exception swallowing in mark_exported",
                "reliability_errors",
                FindingSeverity.HIGH,
                3,
                {"path": "export_batch.py", "start_line": 2, "end_line": 5},
                "Catching bare Exception with pass hides DB write failures.",
                "Log the exception with context and re-raise or mark FAILED.",
            ),
        ],
    },
    {
        "track_slug": "mysql",
        "level_num": 6,
        "status": LlmCaseStatus.RESERVE,
        "scenario_md": "Monthly payout summary takes 19s on 1.4M rows during peak hours.",
        "learner_task_md": "Review schema DDL and slow query trace to identify missing composite index.",
        "evidence_json": [
            {
                "path": "payout_query.sql",
                "language": "sql",
                "content": "SELECT org_id, SUM(amount) FROM payouts WHERE status='PAID' AND paid_at >= '2026-11-01' GROUP BY org_id;",
            }
        ],
        "reference_solution_md": "Add composite index (status, paid_at, org_id, amount).",
        "fingerprint_json": {"domain": "payouts", "classes": ["performance_scale"], "pattern": "missing_index"},
        "findings": [
            (
                "MY06-F01",
                "Missing composite index on payouts(status, paid_at)",
                "performance_scale",
                FindingSeverity.HIGH,
                3,
                {"path": "payout_query.sql", "start_line": 1, "end_line": 1},
                "Full table scan on 1.4M rows without composite (status, paid_at) index.",
                "Add INDEX idx_payout_status_paid_at (status, paid_at, org_id).",
            ),
        ],
    },
    {
        "track_slug": "django",
        "level_num": 7,
        "status": LlmCaseStatus.ACTIVE,
        "scenario_md": "Course list endpoint triggers 180+ SQL queries per request.",
        "learner_task_md": "Inspect `views.py` and `serializers.py` to find the N+1 query root cause.",
        "evidence_json": [
            {
                "path": "serializers.py",
                "language": "python",
                "content": "class CourseSerializer(serializers.ModelSerializer):\n    author = serializers.SerializerMethodField()\n    def get_author(self, obj): return obj.author.name\n",
            }
        ],
        "reference_solution_md": "Add select_related('author') on queryset.",
        "fingerprint_json": {"domain": "courses", "classes": ["performance_scale"], "pattern": "n_plus_one"},
        "findings": [
            (
                "DJ07-F01",
                "N+1 query on Course.author inside CourseSerializer",
                "performance_scale",
                FindingSeverity.HIGH,
                3,
                {"path": "serializers.py", "start_line": 1, "end_line": 3},
                "Accessing obj.author without select_related fires 1 query per serialized course.",
                "Use Course.objects.select_related('author').",
            ),
        ],
    },
    {
        "track_slug": "react",
        "level_num": 8,
        "status": LlmCaseStatus.RESERVE,
        "scenario_md": "Switching exam tabs duplicates countdown intervals and drifts timer display.",
        "learner_task_md": "Analyze `useCountdown.ts` for hook lifecycle and dependency bugs.",
        "evidence_json": [
            {
                "path": "useCountdown.ts",
                "language": "typescript",
                "content": "useEffect(() => { const id = setInterval(() => setLeft(left - 1), 1000); return () => clearInterval(id); }, [left]);",
            }
        ],
        "reference_solution_md": "Derive remaining seconds from server deadline instead of rebuilding interval on [left].",
        "fingerprint_json": {"domain": "exams", "classes": ["state_lifecycle"], "pattern": "interval_drift"},
        "findings": [
            (
                "RE08-F01",
                "setInterval recreated every second due to [left] dependency",
                "state_lifecycle",
                FindingSeverity.HIGH,
                3,
                {"path": "useCountdown.ts", "start_line": 1, "end_line": 1},
                "Rebuilding interval on every state tick leaks drift when browser tabs throttle timers.",
                "Compute delta against UTC deadline inside one stable interval.",
            ),
        ],
    },
]


def _sha_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _upsert_user(email: str, role: str, display_name: str, preferred_track: Track | None, total_xp: int, streak: int) -> User:
    user, created = User.objects.get_or_create(
        email=email,
        defaults={
            "role": role,
            "is_staff": role == UserRole.ADMIN,
            "is_superuser": role == UserRole.ADMIN,
        },
    )
    if created:
        user.set_password(DEMO_PASSWORD)
        user.save()

    Profile.objects.update_or_create(
        user=user,
        defaults={
            "display_name": display_name,
            "preferred_track": preferred_track,
            "total_xp": total_xp,
            "current_streak": streak,
            "longest_streak": max(streak, 7),
            "last_passed_date": timezone.now().date(),
        },
    )
    return user


class Command(BaseCommand):
    help = "Seed realistic demo users, L1-L10 LLM cases, attempts, evaluations, disputes, and flags."

    @transaction.atomic
    def handle(self, *args, **options):
        if not Track.objects.exists():
            raise CommandError("Run `python manage.py seed_curriculum` before `seed_demo_data`.")
        if not LargeProject.objects.filter(code="LP-01").exists():
            raise CommandError("Run `python manage.py import_content_bank` before `seed_demo_data`.")

        now = timezone.now()
        cs01 = Track.objects.get(slug="cs-01")
        cs09 = Track.objects.get(slug="cs-09")
        py_track = Track.objects.get(slug="python")
        dj_track = Track.objects.get(slug="django")

        admin = _upsert_user("admin@debugforge.dev", UserRole.ADMIN, "Admin Operator", cs09, 0, 0)
        reviewer = _upsert_user("reviewer@debugforge.dev", UserRole.REVIEWER, "Lead Reviewer", cs09, 0, 0)
        aarav = _upsert_user("aarav.patel@example.com", UserRole.LEARNER, "Aarav Patel", cs09, 1850, 4)
        maya = _upsert_user("maya.chen@example.com", UserRole.LEARNER, "Maya Chen", cs09, 4450, 7)

        TimeAccommodation.objects.get_or_create(
            user=aarav,
            multiplier=Decimal("1.25"),
            defaults={"reason": "Verified extended-time accommodation", "granted_by": admin, "is_active": True},
        )

        # Seed L1-L10 reserve/active LlmCases + ReferenceFindings
        seeded_cases: dict[str, LlmCase] = {}
        for item in LLM_CASE_FIXTURES:
            t = Track.objects.get(slug=item["track_slug"])
            lvl = Level.objects.get(track=t, number=item["level_num"])
            case, _ = LlmCase.objects.get_or_create(
                track=t,
                level=lvl,
                scenario_md=item["scenario_md"],
                defaults={
                    "learner_task_md": item["learner_task_md"],
                    "evidence_json": item["evidence_json"],
                    "reference_solution_md": item["reference_solution_md"],
                    "fingerprint_json": item["fingerprint_json"],
                    "status": item["status"],
                    "generator_model": "gemini-flash-lite",
                    "validator_json": {"valid": True, "score": 1.0},
                    "prompt_version": "v1",
                },
            )
            seeded_cases[t.slug] = case
            for key, title, cat, sev, wt, ev_ref, rc, fix in item["findings"]:
                ReferenceFinding.objects.get_or_create(
                    llm_case=case,
                    finding_key=key,
                    defaults={
                        "owner_type": FindingOwnerType.LLM_CASE,
                        "project": None,
                        "brief_levels_json": [item["level_num"]],
                        "track_scope_json": [t.slug],
                        "title": title,
                        "category": cat,
                        "severity": sev,
                        "weight": wt,
                        "evidence_json": ev_ref,
                        "root_cause_md": rc,
                        "accepted_fixes_md": fix,
                    },
                )

        # Aarav: Python L1-L5 progression + evaluated L4 attempt with 1 hint
        py_l4 = Level.objects.get(track=py_track, number=4)
        py_attempt = self._seed_llm_attempt(
            user=aarav,
            track=py_track,
            level=py_l4,
            case=seeded_cases["python"],
            attempt_no=1,
            started=now - timedelta(days=3),
            score=Decimal("94.0"),
            passed=True,
            gate=False,
            xp=125,
            reason=XpReason.FIRST_TRY_BONUS,
            hint_used=True,
        )
        for num in range(1, 6):
            lvl = Level.objects.get(track=py_track, number=num)
            LevelProgress.objects.update_or_create(
                user=aarav,
                track=py_track,
                level=lvl,
                defaults={
                    "state": ProgressState.PASSED,
                    "best_score": Decimal("94.0"),
                    "passed_attempt": py_attempt if num == 4 else None,
                },
            )
        LevelProgress.objects.update_or_create(
            user=aarav,
            track=py_track,
            level=Level.objects.get(track=py_track, number=6),
            defaults={"state": ProgressState.AVAILABLE},
        )

        # Aarav: cs-01 L11 PASS (LP-01) and L12 FAIL with Dispute (LP-03)
        lp01 = LargeProject.objects.get(code="LP-01", version=1)
        lp03 = LargeProject.objects.get(code="LP-03", version=1)
        lp09 = LargeProject.objects.get(code="LP-09", version=1)
        m01 = LargeProject.objects.get(code="MASTER-01", version=1)

        cs01_l11 = Level.objects.get(track=cs01, number=11)
        a_l11 = self._seed_project_attempt(
            user=aarav,
            track=cs01,
            level=cs01_l11,
            project=lp01,
            brief_level=11,
            attempt_no=1,
            started=now - timedelta(days=2),
            score=Decimal("93.5"),
            passed=True,
            gate=False,
            spread=Decimal("2.5"),
            xp=625,
        )
        LevelProgress.objects.update_or_create(
            user=aarav,
            track=cs01,
            level=cs01_l11,
            defaults={"state": ProgressState.PASSED, "best_score": Decimal("93.5"), "passed_attempt": a_l11},
        )

        cs01_l12 = Level.objects.get(track=cs01, number=12)
        a_l12 = self._seed_project_attempt(
            user=aarav,
            track=cs01,
            level=cs01_l12,
            project=lp03,
            brief_level=12,
            attempt_no=1,
            started=now - timedelta(hours=10),
            score=Decimal("86.0"),
            passed=False,
            gate=False,
            spread=Decimal("3.0"),
            xp=0,
        )
        LevelProgress.objects.update_or_create(
            user=aarav,
            track=cs01,
            level=cs01_l12,
            defaults={
                "state": ProgressState.AVAILABLE,
                "best_score": Decimal("86.0"),
                "consecutive_fails": 1,
                "locked_until": now + timedelta(hours=14),
            },
        )
        Dispute.objects.get_or_create(
            evaluation=a_l12.submission.evaluation,
            defaults={
                "raised_by": aarav,
                "reason_md": "Cited webhook lock row and rollback line numbers in Section 3.",
                "status": DisputeStatus.OPEN,
            },
        )

        # Aarav: ACTIVE in-progress attempt on cs-09 L11 (LP-09)
        cs09_l11 = Level.objects.get(track=cs09, number=11)
        assign_aarav_active, _ = ProjectAssignment.objects.get_or_create(
            user=aarav,
            project=lp09,
            brief_level=11,
            cycle_no=1,
        )
        active_lock = f"{aarav.id}:{cs09.id}"
        active_attempt, _ = Attempt.objects.get_or_create(
            user=aarav,
            track=cs09,
            level=cs09_l11,
            attempt_no=1,
            defaults={
                "case_kind": AttemptCaseKind.PROJECT_BANK,
                "assignment": assign_aarav_active,
                "status": AttemptStatus.ACTIVE,
                "active_lock_key": active_lock,
                "started_at": now - timedelta(minutes=45),
                "deadline_at": now + timedelta(hours=11, minutes=45),
                "first_download_at": now - timedelta(minutes=40),
                "time_limit_seconds": 36000,
                "multiplier_applied": Decimal("1.25"),
            },
        )
        ReportDraft.objects.get_or_create(
            attempt=active_attempt,
            defaults={
                "content_json": {
                    "case_summary": "Initial audit of authStorage.ts and courses API endpoints.",
                    "findings": [{"title": "JWT tokens persisted in localStorage", "status": "Confirmed"}],
                },
                "word_count": 42,
                "version": 3,
            },
        )
        DownloadEvent.objects.get_or_create(
            attempt=active_attempt,
            user=aarav,
            defaults={"watermark_hash": _sha_hex(f"{active_attempt.id}:{aarav.id}"), "ip_hash": _sha_hex("127.0.0.1")},
        )

        # Maya: Cleared MASTER-01 L15 on cs-09 + flagged Judge spread on django L7
        cs09_l15 = Level.objects.get(track=cs09, number=15)
        a_m01 = self._seed_project_attempt(
            user=maya,
            track=cs09,
            level=cs09_l15,
            project=m01,
            brief_level=15,
            attempt_no=1,
            started=now - timedelta(days=1),
            score=Decimal("91.5"),
            passed=True,
            gate=False,
            spread=Decimal("2.0"),
            xp=1875,
        )
        LevelProgress.objects.update_or_create(
            user=maya,
            track=cs09,
            level=cs09_l15,
            defaults={"state": ProgressState.PASSED, "best_score": Decimal("91.5"), "passed_attempt": a_m01},
        )

        dj_l7 = Level.objects.get(track=dj_track, number=7)
        a_dj = self._seed_llm_attempt(
            user=maya,
            track=dj_track,
            level=dj_l7,
            case=seeded_cases["django"],
            attempt_no=1,
            started=now - timedelta(hours=5),
            score=Decimal("88.5"),
            passed=False,
            gate=False,
            xp=0,
            reason=XpReason.LEVEL_PASS,
            hint_used=False,
        )
        IntegrityFlag.objects.get_or_create(
            attempt=a_dj,
            user=maya,
            flag_type=FlagType.JUDGE_SPREAD,
            defaults={
                "details_json": {"judge_scores": [83.0, 88.5, 92.5], "spread": 9.5},
                "status": FlagStatus.OPEN,
            },
        )

        # Achievements & Ops Audit logs
        for slug in ("first-fix", "streak-3", "bank-auditor"):
            ach = Achievement.objects.get(slug=slug)
            UserAchievement.objects.get_or_create(user=aarav, achievement=ach, defaults={"attempt": a_l11})
        for slug in ("first-fix", "streak-3", "bank-auditor", "master-architect"):
            ach = Achievement.objects.get(slug=slug)
            UserAchievement.objects.get_or_create(user=maya, achievement=ach, defaults={"attempt": a_m01})

        judge_tpl = PromptTemplate.objects.get(name=PromptName.JUDGE, version="v1")
        LlmCallLog.objects.get_or_create(
            attempt=a_m01,
            purpose="JUDGE",
            model="gemini-flash",
            defaults={
                "prompt_template": judge_tpl,
                "prompt_version": "v1",
                "tokens_in": 4820,
                "tokens_out": 910,
                "latency_ms": 2340,
                "status": LlmCallStatus.SUCCESS,
                "correlation_id": uuid.uuid4(),
            },
        )
        AuditLog.objects.get_or_create(
            actor=admin,
            action="GRANT_TIME_ACCOMMODATION",
            target_type="User",
            target_id=str(aarav.id),
            defaults={"after_json": {"multiplier": "1.25"}},
        )
        AuditLog.objects.get_or_create(
            actor=reviewer,
            action="OPEN_FLAG_TRIAGE",
            target_type="Attempt",
            target_id=str(a_dj.id),
            defaults={"after_json": {"flag_type": FlagType.JUDGE_SPREAD}},
        )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded demo data: {User.objects.count()} users (password='{DEMO_PASSWORD}'), "
                f"{LlmCase.objects.count()} L1-10 cases, {Attempt.objects.count()} attempts, "
                f"{Evaluation.objects.count()} evaluations, {Dispute.objects.count()} disputes, "
                f"{IntegrityFlag.objects.count()} integrity flags."
            )
        )

    @staticmethod
    def _seed_llm_attempt(
        *,
        user: User,
        track: Track,
        level: Level,
        case: LlmCase,
        attempt_no: int,
        started,
        score: Decimal,
        passed: bool,
        gate: bool,
        xp: int,
        reason: str,
        hint_used: bool,
    ) -> Attempt:
        attempt, _ = Attempt.objects.get_or_create(
            user=user,
            track=track,
            level=level,
            attempt_no=attempt_no,
            defaults={
                "case_kind": AttemptCaseKind.LLM_CASE,
                "llm_case": case,
                "status": AttemptStatus.EVALUATED,
                "active_lock_key": None,
                "started_at": started,
                "deadline_at": started + timedelta(seconds=level.time_limit_seconds),
                "submitted_at": started + timedelta(minutes=22),
                "submit_reason": SubmitReason.MANUAL,
                "time_limit_seconds": level.time_limit_seconds,
            },
        )
        ServedCase.objects.get_or_create(
            user=user,
            llm_case=case,
            defaults={"first_attempt_id": attempt.id},
        )
        if hint_used:
            HintUsage.objects.get_or_create(
                attempt=attempt,
                hint_number=1,
                defaults={"prompt_question": "Where are DB write errors handled?", "hint_text": "Inspect the try/except block around save_row."},
            )
        ReportDraft.objects.get_or_create(attempt=attempt, defaults={"content_json": {"summary": case.scenario_md}, "word_count": 120})
        sub, _ = Submission.objects.get_or_create(
            attempt=attempt,
            defaults={"source": SubmissionSource.FORM, "content_json": {"summary": case.scenario_md}, "word_count": 180, "submitted_at": attempt.submitted_at},
        )
        ev, _ = Evaluation.objects.get_or_create(
            submission=sub,
            defaults={
                "rubric": level.rubric,
                "rubric_version": level.rubric.version,
                "criteria_json": {"coverage": 25.0 if passed else 20.0, "evidence_root_cause": 18.0},
                "total_score": score,
                "passed": passed,
                "gate_applied": gate,
                "feedback_json": {"strengths": ["Clear location references"], "missed_categories": [] if passed else ["performance_scale"]},
                "status": EvaluationStatus.COMPLETED,
            },
        )
        EvaluationRun.objects.get_or_create(evaluation=ev, run_no=1, defaults={"model": "gemini-flash", "prompt_version": "v1", "tokens_in": 1100, "tokens_out": 320, "latency_ms": 840})
        rf = ReferenceFinding.objects.filter(llm_case=case).first()
        if rf:
            FindingMatch.objects.get_or_create(
                evaluation=ev,
                reference_finding=rf,
                defaults={"credit": Decimal("1.00") if passed else Decimal("0.50"), "quote": "Caught root cause", "reasoning": "Verified line ref"},
            )
        if xp > 0 and not XpLedger.objects.filter(user=user, attempt=attempt).exists():
            XpLedger.objects.create(user=user, attempt=attempt, amount=xp, reason=reason)
        return attempt

    @staticmethod
    def _seed_project_attempt(
        *,
        user: User,
        track: Track,
        level: Level,
        project: LargeProject,
        brief_level: int,
        attempt_no: int,
        started,
        score: Decimal,
        passed: bool,
        gate: bool,
        spread: Decimal,
        xp: int,
    ) -> Attempt:
        assign, _ = ProjectAssignment.objects.get_or_create(user=user, project=project, brief_level=brief_level, cycle_no=1)
        attempt, _ = Attempt.objects.get_or_create(
            user=user,
            track=track,
            level=level,
            attempt_no=attempt_no,
            defaults={
                "case_kind": AttemptCaseKind.MASTER_PROJECT if project.is_master else AttemptCaseKind.PROJECT_BANK,
                "assignment": assign,
                "status": AttemptStatus.EVALUATED,
                "active_lock_key": None,
                "started_at": started,
                "deadline_at": started + timedelta(seconds=level.time_limit_seconds),
                "first_download_at": started + timedelta(minutes=2),
                "submitted_at": started + timedelta(hours=3),
                "submit_reason": SubmitReason.MANUAL,
                "time_limit_seconds": level.time_limit_seconds,
            },
        )
        DownloadEvent.objects.get_or_create(
            attempt=attempt,
            user=user,
            defaults={"watermark_hash": _sha_hex(f"{attempt.id}:{user.id}"), "ip_hash": _sha_hex("127.0.0.1")},
        )
        ReportDraft.objects.get_or_create(attempt=attempt, defaults={"content_json": {"summary": project.title}, "word_count": 900})
        sub, _ = Submission.objects.get_or_create(
            attempt=attempt,
            defaults={"source": SubmissionSource.UPLOAD, "content_json": {"summary": project.title}, "word_count": 1450, "submitted_at": attempt.submitted_at},
        )
        ev, _ = Evaluation.objects.get_or_create(
            submission=sub,
            defaults={
                "rubric": level.rubric,
                "rubric_version": level.rubric.version,
                "criteria_json": {"coverage": 31.5 if passed else 28.0, "evidence_root_cause": 18.0},
                "total_score": score,
                "passed": passed,
                "gate_applied": gate,
                "spread_marks": spread,
                "feedback_json": {"strengths": ["Strong root cause & remediation"], "missed_categories": [] if passed else ["state_lifecycle"]},
                "status": EvaluationStatus.COMPLETED,
            },
        )
        for run_no in (1, 2, 3):
            EvaluationRun.objects.get_or_create(
                evaluation=ev,
                run_no=run_no,
                defaults={"model": "gemini-flash", "prompt_version": "v1", "tokens_in": 4200, "tokens_out": 850, "latency_ms": 1950 + run_no * 80},
            )
        for rf in ReferenceFinding.objects.filter(project=project)[:3]:
            FindingMatch.objects.get_or_create(
                evaluation=ev,
                reference_finding=rf,
                defaults={"credit": Decimal("1.00") if passed else Decimal("0.50"), "quote": rf.title, "reasoning": "Matched evidence"},
            )
        if xp > 0 and not XpLedger.objects.filter(user=user, attempt=attempt).exists():
            XpLedger.objects.create(user=user, attempt=attempt, amount=xp, reason=XpReason.LEVEL_PASS)
        return attempt
