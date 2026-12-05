"""Unit & API tests for Step 4: Storage backends (Local & S3/R2 SigV4), Admin ZIP upload, and reserve seeder."""

from __future__ import annotations

from decimal import Decimal
import io
import zipfile

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
import pytest
from rest_framework.test import APIClient

from apps.accounts.models import Profile, User, UserRole
from apps.adminops.models import AuditLog, VectorOutbox
from apps.catalog.models import Track
from apps.curriculum.models import Level
from apps.llmcases.models import LlmCase, LlmCaseStatus
from apps.progression.models import LevelProgress, ProgressState
from apps.projectbank.models import LargeProject, ProjectBrief, ProjectStatus
from apps.common.storage import (
    LocalStorageBackend,
    S3CompatibleStorageBackend,
    StorageError,
    get_storage_backend,
)


class _FakeHttpResponse:
    def __init__(self, body: bytes = b""):
        self._body = body

    def read(self) -> bytes:
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def _zip_bytes(entries: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
    return buf.getvalue()


def test_local_storage_backend_and_path_traversal(tmp_path):
    store = LocalStorageBackend(root=tmp_path)
    key = store.put_bytes("projects/LP-99/v1/source.zip", b"hello-zip")
    assert key == "projects/LP-99/v1/source.zip"
    assert store.exists(key) is True
    assert store.get_bytes(key) == b"hello-zip"
    assert store.exists("projects/missing.zip") is False

    with pytest.raises(StorageError):
        store.put_bytes("../../escape.txt", b"bad")
    with pytest.raises(StorageError):
        store.get_bytes("C:/Windows/win.ini")


def test_s3_compatible_sigv4_storage_and_presign(monkeypatch, settings):
    settings.STORAGE_BACKEND = "r2"
    settings.S3_ENDPOINT_URL = "https://acct.r2.cloudflarestorage.com"
    settings.S3_ACCESS_KEY_ID = "TESTKEY123"
    settings.S3_SECRET_ACCESS_KEY = "TESTSECRET456"
    settings.S3_BUCKET_NAME = "debugforge-assets"
    settings.S3_REGION = "auto"

    backend = get_storage_backend()
    assert isinstance(backend, S3CompatibleStorageBackend)

    seen_calls: list[tuple[str, str, dict]] = []

    def _mock_urlopen(req, timeout=15):
        seen_calls.append((req.get_method(), req.full_url, dict(req.headers)))
        if req.get_method() == "GET":
            return _FakeHttpResponse(b"remote-bytes")
        return _FakeHttpResponse(b"")

    monkeypatch.setattr("urllib.request.urlopen", _mock_urlopen)

    key = backend.put_bytes("projects/LP-01/v1/source.zip", b"zip-payload", content_type="application/zip")
    assert key == "projects/LP-01/v1/source.zip"
    assert backend.exists(key) is True
    assert backend.get_bytes(key) == b"remote-bytes"

    put_method, put_url, put_headers = seen_calls[0]
    assert put_method == "PUT"
    assert put_url == "https://acct.r2.cloudflarestorage.com/debugforge-assets/projects/LP-01/v1/source.zip"
    assert "AWS4-HMAC-SHA256 Credential=TESTKEY123/" in put_headers.get("Authorization", "")
    assert "X-amz-date" in put_headers

    signed_url = backend.presign_get_url(key, expires_seconds=120)
    assert "X-Amz-Algorithm=AWS4-HMAC-SHA256" in signed_url
    assert "X-Amz-Expires=120" in signed_url
    assert "X-Amz-Signature=" in signed_url


@pytest.mark.django_db
def test_admin_project_zip_upload_validation_and_download(tmp_path, settings):
    settings.LOCAL_STORAGE_ROOT = tmp_path
    settings.STORAGE_BACKEND = "local"
    call_command("seed_curriculum")

    learner = User.objects.create_user(email="zip.learner@example.com", password="PassWord!234")
    admin = User.objects.create_user(email="zip.admin@example.com", password="PassWord!234", role=UserRole.ADMIN, is_staff=True)
    Profile.objects.create(user=learner, display_name="ZipL")
    Profile.objects.create(user=admin, display_name="ZipA")

    proj = LargeProject.objects.create(
        code="LP-90",
        version=1,
        folder_id="LP90_custom",
        title="Custom Upload Project",
        is_master=False,
        eligible_tracks_json=["cs-01"],
        time_limit_hours=Decimal("6.0"),
        pass_mark=Decimal("90.0"),
        storage_key="",
        checksum="",
        status=ProjectStatus.DRAFT,
    )
    ProjectBrief.objects.create(
        project=proj,
        level_number=11,
        brief_md="# Brief L11\nInspect `app.py`.",
        report_template_md="## Case Summary\n...",
    )

    learner_client = APIClient()
    learner_client.force_authenticate(user=learner)
    denied = learner_client.post(
        f"/api/v1/admin/projects/{proj.id}/upload-zip",
        {"file": SimpleUploadedFile("ok.zip", _zip_bytes({"app.py": b"x = 1\n"}), content_type="application/zip")},
        format="multipart",
    )
    assert denied.status_code == 403

    admin_client = APIClient()
    admin_client.force_authenticate(user=admin)

    # Reject Zip-Slip traversal
    slip_zip = _zip_bytes({"../evil.py": b"print(1)"})
    bad_slip = admin_client.post(
        f"/api/v1/admin/projects/{proj.id}/upload-zip",
        {"file": SimpleUploadedFile("slip.zip", slip_zip, content_type="application/zip")},
        format="multipart",
    )
    assert bad_slip.status_code == 400
    assert bad_slip.data["error"]["code"] == "UNSAFE_ARCHIVE_PATH"

    # Reject secret / solution leaks
    leak_zip = _zip_bytes({"solution/answers.md": b"secret", "app.py": b"x = 1\n"})
    bad_leak = admin_client.post(
        f"/api/v1/admin/projects/{proj.id}/upload-zip",
        {"file": SimpleUploadedFile("leak.zip", leak_zip, content_type="application/zip")},
        format="multipart",
    )
    assert bad_leak.status_code == 400
    assert bad_leak.data["error"]["code"] == "FORBIDDEN_CONTENT_IN_ZIP"

    # Reject suspected API keys in source
    key_zip = _zip_bytes({"config.py": b"TOKEN = 'AIzaSyDummySecretValueForTesting12345'\n"})
    bad_key = admin_client.post(
        f"/api/v1/admin/projects/{proj.id}/upload-zip",
        {"file": SimpleUploadedFile("key.zip", key_zip, content_type="application/zip")},
        format="multipart",
    )
    assert bad_key.status_code == 400
    assert bad_key.data["error"]["code"] == "FORBIDDEN_CONTENT_IN_ZIP"

    # Upload clean valid ZIP -> manifest, checksum, VectorOutbox chunks, AuditLog
    clean_raw = _zip_bytes(
        {
            "app.py": b"def handler(req):\n    return req\n",
            "README.md": b"# LP-90\nStatic audit package.\n",
        }
    )
    ok = admin_client.post(
        f"/api/v1/admin/projects/{proj.id}/upload-zip",
        {"file": SimpleUploadedFile("clean.zip", clean_raw, content_type="application/zip")},
        format="multipart",
    )
    assert ok.status_code == 200
    assert ok.data["files_count"] == 2
    assert ok.data["chunks_queued"] == 2

    proj.refresh_from_db()
    assert proj.storage_key == "projects/LP-90/v1/source.zip"
    assert "app.py" in proj.manifest_json
    assert proj.manifest_json["app.py"]["lines"] == 2
    assert VectorOutbox.objects.filter(collection="project_chunks", entity_id__startswith=f"{proj.id}:").count() == 2
    assert AuditLog.objects.filter(action="UPLOAD_PROJECT_ZIP", target_id=str(proj.id)).exists()


@pytest.mark.django_db
def test_seed_reserve_cases_idempotent_and_playable_offline():
    call_command("seed_curriculum")
    call_command("seed_reserve_cases")
    first_count = LlmCase.objects.filter(status=LlmCaseStatus.RESERVE).count()
    assert first_count >= 20

    # Idempotent re-run creates 0 new rows
    call_command("seed_reserve_cases")
    assert LlmCase.objects.filter(status=LlmCaseStatus.RESERVE).count() == first_count

    # Verify offline AttemptStartView succeeds on L1 tracks using seeded reserve cases
    cache.clear()
    user = User.objects.create_user(email="offline.l1@example.com", password="PassWord!234")
    Profile.objects.create(user=user, display_name="OfflineL1")
    client = APIClient()
    client.force_authenticate(user=user)

    for slug in ("python", "javascript", "react"):
        resp = client.post("/api/v1/attempts", {"track": slug, "level_number": 1}, format="json")
        assert resp.status_code == 201
        assert resp.data["case_kind"] == "LLM_CASE"
    _ = (Track, Level, LevelProgress, ProgressState)
