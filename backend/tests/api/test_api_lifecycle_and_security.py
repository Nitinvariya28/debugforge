"""End-to-end API tests covering auth cookies, L11 lifecycle, isolation, timeout, disputes, and admin ops."""

from __future__ import annotations

from datetime import timedelta
import io
import json
import zipfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.utils import timezone
import pytest
from rest_framework.test import APIClient

from apps.accounts.models import Profile, User, UserRole
from apps.attempts.models import Attempt, AttemptStatus
from apps.progression.models import LevelProgress, ProgressState
from apps.projectbank.models import LargeProject


def _auth_client(email: str, password: str = "PassWord!234", role: str = UserRole.LEARNER) -> tuple[APIClient, User]:
    user = User.objects.create_user(
        email=email,
        password=password,
        role=role,
        is_staff=(role == UserRole.ADMIN),
    )
    Profile.objects.create(user=user, display_name=email.split("@")[0])
    client = APIClient()
    resp = client.post("/api/v1/auth/login", {"email": email, "password": password}, format="json")
    assert resp.status_code == 200
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {resp.data['access']}")
    return client, user


@pytest.mark.django_db
def test_auth_cookie_rotation_and_me_protection():
    client = APIClient()
    reg = client.post(
        "/api/v1/auth/register",
        {"email": "new.learner@example.com", "password": "SafePassword!99", "display_name": "Nia"},
        format="json",
    )
    assert reg.status_code == 201
    assert "df_refresh" in reg.cookies
    assert reg.cookies["df_refresh"]["httponly"] is True
    first_refresh = reg.cookies["df_refresh"].value

    # Refresh rotates cookie and blacklists old refresh token
    ref = client.post("/api/v1/auth/refresh", {}, format="json")
    assert ref.status_code == 200
    assert "access" in ref.data
    assert ref.cookies["df_refresh"].value != first_refresh

    # Replaying old blacklisted refresh token fails with 401
    replay_client = APIClient()
    replay_client.cookies["df_refresh"] = first_refresh
    replay = replay_client.post("/api/v1/auth/refresh", {}, format="json")
    assert replay.status_code == 401

    client.credentials(HTTP_AUTHORIZATION=f"Bearer {ref.data['access']}")
    bad_patch = client.patch("/api/v1/me", {"role": "ADMIN"}, format="json")
    assert bad_patch.status_code == 400
    assert bad_patch.data["error"]["code"] == "VALIDATION_ERROR"

    out = client.post("/api/v1/auth/logout", {}, format="json")
    assert out.status_code == 204


@pytest.mark.django_db
def test_l11_attempt_zip_draft_isolation_dispute_and_admin_ops(tmp_path, settings):
    settings.LOCAL_STORAGE_ROOT = tmp_path
    call_command("seed_curriculum")
    call_command("import_content_bank")

    # Make cs-01 eligible_count >= 3 or ensure LP-01/03/09 cover python/django for L11
    learner_client, learner = _auth_client("learner1@example.com")
    other_client, _ = _auth_client("other@example.com")
    admin_client, _ = _auth_client("admin@example.com", role=UserRole.ADMIN)

    # Mark python L1-L10 passed on django track and cs-01 L1-L10 passed for L11 entry
    from apps.catalog.models import Track
    from apps.curriculum.models import Level

    cs01 = Track.objects.get(slug="cs-01")
    for slug in cs01.prerequisites_json:
        t = Track.objects.get(slug=slug)
        lvl5 = Level.objects.get(track=t, number=5)
        LevelProgress.objects.create(user=learner, track=t, level=lvl5, state=ProgressState.PASSED)
    for num in range(1, 11):
        lvl = Level.objects.get(track=cs01, number=num)
        LevelProgress.objects.create(user=learner, track=cs01, level=lvl, state=ProgressState.PASSED)

    # Set cs-01 eligible count to 3 via admin rule-config or LargeProject tag for test
    for lp in LargeProject.objects.filter(is_master=False):
        if "cs-01" not in lp.eligible_tracks_json:
            lp.eligible_tracks_json = [*lp.eligible_tracks_json, "cs-01"]
            lp.save(update_fields=["eligible_tracks_json"])
    cs01.projects_eligible_count = 3
    cs01.save(update_fields=["projects_eligible_count"])

    # Learner cannot access /admin/disputes
    assert learner_client.get("/api/v1/admin/disputes").status_code == 403

    # Start L11 attempt
    start = learner_client.post("/api/v1/attempts", {"track": "cs-01", "level_number": 11}, format="json")
    assert start.status_code == 201
    attempt_id = start.data["id"]

    # Cross-user access denied (403)
    assert other_client.get(f"/api/v1/attempts/{attempt_id}").status_code == 403

    # Active detail leaks zero reference secrets
    detail = learner_client.get(f"/api/v1/attempts/{attempt_id}")
    assert detail.status_code == 200
    assert "reference_findings" not in json.dumps(detail.data)
    assert "root_cause_md" not in json.dumps(detail.data)

    # Download watermarked ZIP excludes solution/
    dl = learner_client.get(f"/api/v1/attempts/{attempt_id}/download")
    assert dl.status_code == 200
    with zipfile.ZipFile(io.BytesIO(dl.content)) as zf:
        names = zf.namelist()
        assert "BRIEF_L11.md" in names
        assert "REPORT_TEMPLATE.md" in names
        assert "MANIFEST.json" in names
        assert not any(n.startswith("solution/") or "reference_findings" in n for n in names)

    # Optimistic draft save + stale version 409 conflict
    d1 = learner_client.put(
        f"/api/v1/attempts/{attempt_id}/draft",
        {"version": 1, "content_json": {"case_summary": "Draft 1", "findings": []}},
        format="json",
    )
    assert d1.status_code == 200
    assert d1.data["version"] == 2
    stale = learner_client.put(
        f"/api/v1/attempts/{attempt_id}/draft",
        {"version": 1, "content_json": {"case_summary": "Stale", "findings": []}},
        format="json",
    )
    assert stale.status_code == 409

    # Upload .md template parses cleanly
    md_file = SimpleUploadedFile(
        "report.md",
        b"## 1. Case Summary\nAuth checks missing.\n### Finding 1: Missing owner check\n- **Location & Evidence:** src/loans/views.py:62\n- **Root Cause:** Missing user filter.\n",
        content_type="text/markdown",
    )
    up = learner_client.post(f"/api/v1/attempts/{attempt_id}/report-upload", {"file": md_file}, format="multipart")
    assert up.status_code == 200
    assert len(up.data["parsed_content_json"]["findings"]) == 1

    # Submit incomplete report -> FAIL + reference_reveal strictly None
    sub = learner_client.post(
        f"/api/v1/attempts/{attempt_id}/submit",
        {
            "source": "FORM",
            "content_json": {
                "case_summary": "Only noticed one minor issue.",
                "findings": [{"title": "Minor", "location": "README.md", "root_cause": "Doc typo"}],
            },
        },
        format="json",
    )
    assert sub.status_code == 200
    assert sub.data["status"] == "EVALUATED"

    res_fail = learner_client.get(f"/api/v1/attempts/{attempt_id}/result")
    assert res_fail.status_code == 200
    assert res_fail.data["passed"] is False
    assert res_fail.data["reference_reveal"] is None
    assert len(res_fail.data["missed_categories"]) >= 1

    # Dispute + Admin OVERRIDE -> passes & reveals reference + unlocks L12
    eval_id = res_fail.data["evaluation_id"]
    disp = learner_client.post(
        f"/api/v1/evaluations/{eval_id}/dispute",
        {"reason_md": "All findings were covered in uploaded appendix."},
        format="json",
    )
    assert disp.status_code == 201

    from apps.evaluation.models import FindingMatch

    full_credits = {
        fm.reference_finding.finding_key: 1.0
        for fm in FindingMatch.objects.filter(evaluation_id=eval_id).select_related("reference_finding")
    }
    resolved = admin_client.post(
        f"/api/v1/admin/disputes/{disp.data['id']}/resolve",
        {
            "decision": "OVERRIDDEN",
            "resolution_notes": "Confirmed appendix matched findings.",
            "adjusted_finding_credits": full_credits,
            "adjusted_criteria": {
                "evidence_root_cause": 4,
                "technical_correctness": 4,
                "impact_risk": 4,
                "correction": 4,
                "prevention_clarity": 4,
            },
        },
        format="json",
    )
    assert resolved.status_code == 200
    assert resolved.data["passed"] is True

    res_pass = learner_client.get(f"/api/v1/attempts/{attempt_id}/result")
    assert res_pass.status_code == 200
    assert res_pass.data["passed"] is True
    assert res_pass.data["reference_reveal"] is not None
    assert len(res_pass.data["reference_reveal"]["reference_findings"]) >= 6

    # Verify Analytics, Progress, XP, Achievements endpoints return 200
    assert learner_client.get("/api/v1/me/progress").status_code == 200
    assert learner_client.get("/api/v1/me/xp").data["total_xp"] > 0
    assert learner_client.get("/api/v1/me/achievements").status_code == 200
    assert learner_client.get("/api/v1/me/analytics").status_code == 200

    # Verify Admin accommodation + void attempt
    accomm = admin_client.post(
        f"/api/v1/admin/users/{learner.id}/accommodation",
        {"multiplier": "1.50", "reason": "Extended time"},
        format="json",
    )
    assert accomm.status_code == 201
    void_resp = admin_client.post(
        f"/api/v1/admin/attempts/{attempt_id}/void",
        {"reason": "Test cleanup void"},
        format="json",
    )
    assert void_resp.status_code == 200
    assert void_resp.data["status"] == AttemptStatus.VOIDED


@pytest.mark.django_db
def test_lazy_timeout_enforcement_promotes_draft(tmp_path, settings):
    settings.LOCAL_STORAGE_ROOT = tmp_path
    call_command("seed_curriculum")
    call_command("import_content_bank")
    call_command("seed_demo_data")

    client, user = _auth_client("timeout.learner@example.com")
    # Pick existing python track L4 case from seed_demo_data
    start = client.post("/api/v1/attempts", {"track": "python", "level_number": 1}, format="json")
    # Note: seed_demo_data seeded python L4 case; let's test on python L4 with L1-3 passed
    from apps.catalog.models import Track
    from apps.curriculum.models import Level

    assert start.status_code == 503  # no L1 case seeded yet, expected clean 503
    py = Track.objects.get(slug="python")
    for n in (1, 2, 3):
        lvl = Level.objects.get(track=py, number=n)
        LevelProgress.objects.create(user=user, track=py, level=lvl, state=ProgressState.PASSED)

    start_l4 = client.post("/api/v1/attempts", {"track": "python", "level_number": 4}, format="json")
    assert start_l4.status_code == 201
    att_id = start_l4.data["id"]

    # Hint L1-10 max 2 check
    assert client.post(f"/api/v1/attempts/{att_id}/hint", {"question": "Where is error?"}, format="json").status_code == 201
    assert client.post(f"/api/v1/attempts/{att_id}/hint", {"question": "Second hint?"}, format="json").status_code == 201
    assert client.post(f"/api/v1/attempts/{att_id}/hint", {"question": "Third?"}, format="json").status_code == 400

    # Simulate deadline + grace window elapsed -> GET promotes draft to TIMEOUT
    att = Attempt.objects.get(pk=att_id)
    att.deadline_at = timezone.now() - timedelta(minutes=10)
    att.save(update_fields=["deadline_at"])

    after = client.get(f"/api/v1/attempts/{att_id}")
    assert after.status_code == 200
    assert after.data["status"] == AttemptStatus.EVALUATED
    att.refresh_from_db()
    assert att.submit_reason == "TIMEOUT"
    assert att.active_lock_key is None
