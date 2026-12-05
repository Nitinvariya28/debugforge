"""Tests for database consistency reconciliation and Admin user/attempt visibility APIs."""

from __future__ import annotations

import pytest
from django.core.management import call_command
from rest_framework.test import APIClient

from apps.accounts.models import Profile, User, UserRole
from apps.adminops.consistency import audit_database_issues, reconcile_database_consistency
from apps.progression.models import XpLedger


@pytest.mark.django_db
def test_reconcile_database_consistency_and_admin_endpoints(tmp_path, settings):
    settings.LOCAL_STORAGE_ROOT = tmp_path
    call_command("seed_curriculum")
    call_command("import_content_bank")
    call_command("seed_demo_data")

    # seed_demo_data creates XP totals without matching full ledger entries -> audit detects drift
    pre_audit = audit_database_issues()
    assert len(pre_audit["xp_drifts"]) >= 1

    admin = User.objects.get(email="admin@debugforge.dev")
    repairs = reconcile_database_consistency(actor=admin)
    assert repairs["xp_ledger_reconciled"] >= 1

    post_audit = audit_database_issues()
    assert post_audit["healthy"] is True

    client = APIClient()
    client.force_authenticate(user=admin)

    ov = client.get("/api/v1/admin/overview")
    assert ov.status_code == 200
    assert ov.data["consistency"]["healthy"] is True
    assert ov.data["counts"]["users"] >= 4

    users_resp = client.get("/api/v1/admin/users")
    assert users_resp.status_code == 200
    assert all(u["xp_consistent"] is True for u in users_resp.data["results"])

    attempts_resp = client.get("/api/v1/admin/attempts")
    assert attempts_resp.status_code == 200
    assert attempts_resp.data["count"] >= 1

    # Self-demotion must be blocked cleanly
    self_patch = client.patch(f"/api/v1/admin/users/{admin.id}", {"role": UserRole.LEARNER}, format="json")
    assert self_patch.status_code == 400

    # Django built-in /admin/ must expose registered DebugForge app models cleanly
    from django.test import Client
    dj_client = Client()
    dj_client.force_login(admin)
    admin_index = dj_client.get("/admin/")
    assert admin_index.status_code == 200
    html = admin_index.content.decode("utf-8")
    for label in ("Users", "Attempts", "Tracks", "Evaluations", "Disputes", "Large projects"):
        assert label in html
    _ = (Profile, XpLedger)
