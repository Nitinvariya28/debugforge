"""Automated archive validator & packager for Admin LargeProject base ZIP uploads."""

from __future__ import annotations

import hashlib
import io
from pathlib import PurePosixPath
import re
import zipfile

from rest_framework import status

from apps.common.exceptions import ApiDomainError

MAX_PROJECT_ZIP_BYTES = 25 * 1024 * 1024

SECRET_PATTERNS = [
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bAIza[0-9A-Za-z\-_]{20,}\b"),
    re.compile(r"\bAQ\.[0-9A-Za-z\-_.]{20,}\b"),
    re.compile(r"\bhf_[0-9A-Za-z]{20,}\b"),
    re.compile(r"\bsk-[0-9A-Za-z]{20,}\b"),
]

FORBIDDEN_NAME_PARTS = {"reference_findings", "solution"}
SKIP_PREFIXES = ("__pycache__/", ".git/")


def validate_and_package_project_zip(
    raw_bytes: bytes,
    *,
    max_bytes: int = MAX_PROJECT_ZIP_BYTES,
) -> tuple[bytes, str, dict[str, dict]]:
    """Verify ZIP safety (Zip-Slip, secrets, solution leaks) and return clean ZIP, checksum, manifest."""
    if len(raw_bytes) > max_bytes:
        raise ApiDomainError(
            code="FILE_TOO_LARGE",
            message=f"Project ZIP exceeds {max_bytes // (1024 * 1024)} MB limit.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    try:
        src_ctx = zipfile.ZipFile(io.BytesIO(raw_bytes), "r")
    except zipfile.BadZipFile as exc:
        raise ApiDomainError(
            code="INVALID_ARCHIVE",
            message="Uploaded file is not a valid ZIP archive.",
            status_code=status.HTTP_400_BAD_REQUEST,
        ) from exc

    clean_buf = io.BytesIO()
    manifest: dict[str, dict] = {}
    with src_ctx as src_zip, zipfile.ZipFile(clean_buf, "w", compression=zipfile.ZIP_DEFLATED) as dst_zip:
        for info in sorted(src_zip.infolist(), key=lambda i: i.filename):
            if info.is_dir():
                continue
            norm = info.filename.replace("\\", "/").strip()
            if norm.startswith("/") or ":" in norm:
                raise ApiDomainError(
                    code="UNSAFE_ARCHIVE_PATH",
                    message=f"Absolute or drive-letter path forbidden in ZIP: `{norm}`",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            parts = PurePosixPath(norm).parts
            if any(p in ("..", ".") for p in parts):
                raise ApiDomainError(
                    code="UNSAFE_ARCHIVE_PATH",
                    message=f"Path traversal forbidden in ZIP: `{norm}`",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            lowered_parts = {p.lower() for p in parts}
            if any(p in FORBIDDEN_NAME_PARTS for p in lowered_parts) or "reference_findings" in norm.lower():
                raise ApiDomainError(
                    code="FORBIDDEN_CONTENT_IN_ZIP",
                    message=f"Forbidden solution/reference file inside ZIP: `{norm}`",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            base_name = parts[-1].lower()
            if base_name == ".env" or (base_name.startswith(".env.") and base_name != ".env.example"):
                raise ApiDomainError(
                    code="FORBIDDEN_CONTENT_IN_ZIP",
                    message=f"Environment secret file `{norm}` must not be packaged in ZIP.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            if any(norm.startswith(pref) or f"/{pref}" in norm for pref in SKIP_PREFIXES) or base_name.endswith(".pyc") or base_name == ".ds_store":
                continue

            content_bytes = src_zip.read(info.filename)
            text_sample = content_bytes[:200_000].decode("utf-8", errors="ignore")
            for pat in SECRET_PATTERNS:
                if pat.search(text_sample):
                    raise ApiDomainError(
                        code="FORBIDDEN_CONTENT_IN_ZIP",
                        message=f"Suspected secret/key detected inside `{norm}`.",
                        status_code=status.HTTP_400_BAD_REQUEST,
                    )

            dst_zip.writestr(norm, content_bytes)
            line_count = len(content_bytes.decode("utf-8", errors="replace").splitlines())
            manifest[norm] = {
                "lines": max(1, line_count),
                "sha256": hashlib.sha256(content_bytes).hexdigest(),
            }

    if not manifest:
        raise ApiDomainError(
            code="EMPTY_ARCHIVE",
            message="Project ZIP contains zero deliverable source files.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    clean_bytes = clean_buf.getvalue()
    checksum = hashlib.sha256(clean_bytes).hexdigest()
    return clean_bytes, checksum, manifest
