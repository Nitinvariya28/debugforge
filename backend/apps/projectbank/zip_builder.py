"""On-demand watermarked ZIP assembler for Level 11-15 project downloads."""

from __future__ import annotations

import hashlib
import io
import json
import zipfile

from django.utils import timezone
from rest_framework import status

from apps.attempts.models import Attempt
from apps.common.exceptions import ApiDomainError
from apps.common.storage import StorageError, get_storage_backend
from apps.projectbank.models import LargeProject, ProjectBrief


def build_attempt_zip_bytes(
    attempt: Attempt,
    project: LargeProject,
    brief: ProjectBrief,
) -> tuple[bytes, str]:
    """Build an in-memory watermarked ZIP combining base source.zip, brief, template, and MANIFEST.json."""
    try:
        base_zip_bytes = get_storage_backend().get_bytes(project.storage_key)
    except StorageError as exc:
        raise ApiDomainError(
            code="PROJECT_ARCHIVE_MISSING",
            message="Base project package is not available on storage.",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        ) from exc

    out_buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(base_zip_bytes), "r") as src_zip, zipfile.ZipFile(
        out_buf, "w", compression=zipfile.ZIP_DEFLATED
    ) as dst_zip:
        for info in src_zip.infolist():
            norm = info.filename.replace("\\", "/")
            if (
                norm.startswith("solution/")
                or "reference_findings" in norm
                or norm in {"REPORT_TEMPLATE.md", "MANIFEST.json"}
            ):
                continue
            dst_zip.writestr(norm, src_zip.read(info.filename))

        dst_zip.writestr(f"BRIEF_L{brief.level_number}.md", brief.brief_md)
        dst_zip.writestr("REPORT_TEMPLATE.md", brief.report_template_md)

        manifest_payload = {
            "attempt_id": str(attempt.id),
            "user_id": attempt.user_id,
            "project_code": project.code,
            "version": project.version,
            "brief_level": brief.level_number,
            "generated_at_utc": timezone.now().isoformat(),
            "files": project.manifest_json,
        }
        manifest_bytes = json.dumps(manifest_payload, indent=2).encode("utf-8")
        dst_zip.writestr("MANIFEST.json", manifest_bytes)

    raw_bytes = out_buf.getvalue()
    watermark_hash = hashlib.sha256(raw_bytes).hexdigest()
    return raw_bytes, watermark_hash
