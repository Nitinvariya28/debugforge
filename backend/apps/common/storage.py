"""Unified storage abstraction: Local filesystem (default) & stdlib AWS SigV4 S3/R2/MinIO REST."""

from __future__ import annotations

from datetime import datetime, timezone as dt_timezone
import hashlib
import hmac
from pathlib import Path, PurePosixPath
from typing import Protocol
import urllib.error
import urllib.parse
import urllib.request

from django.conf import settings


class StorageError(RuntimeError):
    """Raised on invalid storage key, missing object, or upstream S3/R2 transport error."""


def normalize_storage_key(key: str) -> str:
    """Validate and normalize a relative POSIX object key without path traversal."""
    cleaned = (key or "").replace("\\", "/").strip().lstrip("/")
    if not cleaned:
        raise StorageError("Storage key cannot be empty.")
    parts = PurePosixPath(cleaned).parts
    if any(p in ("", ".", "..") or ":" in p for p in parts):
        raise StorageError(f"Invalid storage key: {key}")
    return "/".join(parts)


class StorageBackend(Protocol):
    def put_bytes(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        """Persist raw bytes under key and return normalized key."""

    def get_bytes(self, key: str) -> bytes:
        """Read and return raw bytes for key, or raise StorageError."""

    def exists(self, key: str) -> bool:
        """Return True if key exists in storage."""


class LocalStorageBackend:
    """Filesystem storage under LOCAL_STORAGE_ROOT with path containment enforcement."""

    def __init__(self, root: Path | str | None = None) -> None:
        self.root = Path(root or settings.LOCAL_STORAGE_ROOT).resolve()

    def _resolve_path(self, key: str) -> tuple[str, Path]:
        rel = normalize_storage_key(key)
        target = (self.root / rel).resolve()
        try:
            target.relative_to(self.root)
        except ValueError as exc:
            raise StorageError(f"Path traversal blocked for key: {key}") from exc
        return rel, target

    def put_bytes(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        rel, target = self._resolve_path(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return rel

    def get_bytes(self, key: str) -> bytes:
        _, target = self._resolve_path(key)
        if not target.is_file():
            raise StorageError(f"Object not found on local storage: {key}")
        return target.read_bytes()

    def exists(self, key: str) -> bool:
        _, target = self._resolve_path(key)
        return target.is_file()


def _hmac_sha256(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()


def _sigv4_signing_key(secret_key: str, date_stamp: str, region: str, service: str = "s3") -> bytes:
    k_date = _hmac_sha256(("AWS4" + secret_key).encode("utf-8"), date_stamp)
    k_region = _hmac_sha256(k_date, region)
    k_service = _hmac_sha256(k_region, service)
    return _hmac_sha256(k_service, "aws4_request")


class S3CompatibleStorageBackend:
    """Zero-dependency S3 / Cloudflare R2 / MinIO HTTP REST backend using AWS SigV4."""

    def __init__(
        self,
        *,
        endpoint_url: str | None = None,
        access_key_id: str | None = None,
        secret_access_key: str | None = None,
        bucket_name: str | None = None,
        region: str | None = None,
        timeout_seconds: int | None = None,
    ) -> None:
        self.endpoint_url = (
            endpoint_url if endpoint_url is not None else settings.S3_ENDPOINT_URL
        ).strip().rstrip("/")
        self.access_key_id = (
            access_key_id if access_key_id is not None else settings.S3_ACCESS_KEY_ID
        ).strip()
        self.secret_access_key = (
            secret_access_key if secret_access_key is not None else settings.S3_SECRET_ACCESS_KEY
        ).strip()
        self.bucket_name = (bucket_name or settings.S3_BUCKET_NAME).strip()
        self.region = (region or settings.S3_REGION or "auto").strip()
        self.timeout_seconds = timeout_seconds or int(getattr(settings, "STORAGE_TIMEOUT_SECONDS", 15))

    def _validate_config(self) -> None:
        if not (self.endpoint_url and self.access_key_id and self.secret_access_key and self.bucket_name):
            raise StorageError("S3/R2 storage credentials or endpoint are not configured.")

    def _object_url_parts(self, key: str) -> tuple[str, str, str]:
        self._validate_config()
        rel = normalize_storage_key(key)
        parsed = urllib.parse.urlparse(self.endpoint_url)
        base_path = parsed.path.rstrip("/")
        raw_path = f"{base_path}/{self.bucket_name}/{rel}"
        canonical_uri = urllib.parse.quote(raw_path, safe="/~")
        full_url = f"{parsed.scheme}://{parsed.netloc}{canonical_uri}"
        return full_url, parsed.netloc, canonical_uri

    def _signed_headers(
        self,
        *,
        method: str,
        host: str,
        canonical_uri: str,
        payload_hash: str,
        content_type: str | None = None,
        now_utc: datetime | None = None,
    ) -> dict[str, str]:
        now = now_utc or datetime.now(dt_timezone.utc)
        amz_date = now.strftime("%Y%m%dT%H%M%SZ")
        date_stamp = now.strftime("%Y%m%d")

        headers: dict[str, str] = {
            "host": host,
            "x-amz-content-sha256": payload_hash,
            "x-amz-date": amz_date,
        }
        if content_type:
            headers["content-type"] = content_type

        sorted_keys = sorted(headers.keys())
        canonical_headers = "".join(f"{k}:{headers[k]}\n" for k in sorted_keys)
        signed_headers = ";".join(sorted_keys)
        canonical_request = "\n".join(
            [method, canonical_uri, "", canonical_headers, signed_headers, payload_hash]
        )
        scope = f"{date_stamp}/{self.region}/s3/aws4_request"
        string_to_sign = "\n".join(
            [
                "AWS4-HMAC-SHA256",
                amz_date,
                scope,
                hashlib.sha256(canonical_request.encode("utf-8")).hexdigest(),
            ]
        )
        signing_key = _sigv4_signing_key(self.secret_access_key, date_stamp, self.region, "s3")
        signature = hmac.new(signing_key, string_to_sign.encode("utf-8"), hashlib.sha256).hexdigest()

        out_headers = {
            "x-amz-content-sha256": payload_hash,
            "x-amz-date": amz_date,
            "Authorization": (
                f"AWS4-HMAC-SHA256 Credential={self.access_key_id}/{scope}, "
                f"SignedHeaders={signed_headers}, Signature={signature}"
            ),
        }
        if content_type:
            out_headers["Content-Type"] = content_type
        return out_headers

    def presign_get_url(self, key: str, expires_seconds: int = 300, now_utc: datetime | None = None) -> str:
        """Generate a short-lived SigV4 presigned GET URL without boto3."""
        full_url, host, canonical_uri = self._object_url_parts(key)
        now = now_utc or datetime.now(dt_timezone.utc)
        amz_date = now.strftime("%Y%m%dT%H%M%SZ")
        date_stamp = now.strftime("%Y%m%d")
        scope = f"{date_stamp}/{self.region}/s3/aws4_request"
        query_params = [
            ("X-Amz-Algorithm", "AWS4-HMAC-SHA256"),
            ("X-Amz-Credential", f"{self.access_key_id}/{scope}"),
            ("X-Amz-Date", amz_date),
            ("X-Amz-Expires", str(expires_seconds)),
            ("X-Amz-SignedHeaders", "host"),
        ]
        canonical_query = urllib.parse.urlencode(query_params, quote_via=urllib.parse.quote)
        canonical_request = "\n".join(
            ["GET", canonical_uri, canonical_query, f"host:{host}\n", "host", "UNSIGNED-PAYLOAD"]
        )
        string_to_sign = "\n".join(
            [
                "AWS4-HMAC-SHA256",
                amz_date,
                scope,
                hashlib.sha256(canonical_request.encode("utf-8")).hexdigest(),
            ]
        )
        signing_key = _sigv4_signing_key(self.secret_access_key, date_stamp, self.region, "s3")
        sig = hmac.new(signing_key, string_to_sign.encode("utf-8"), hashlib.sha256).hexdigest()
        return f"{full_url}?{canonical_query}&X-Amz-Signature={sig}"

    def put_bytes(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        rel = normalize_storage_key(key)
        full_url, host, canonical_uri = self._object_url_parts(rel)
        payload_hash = hashlib.sha256(data).hexdigest()
        headers = self._signed_headers(
            method="PUT",
            host=host,
            canonical_uri=canonical_uri,
            payload_hash=payload_hash,
            content_type=content_type,
        )
        req = urllib.request.Request(full_url, data=data, headers=headers, method="PUT")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_seconds):
                return rel
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as exc:
            raise StorageError(f"S3/R2 PUT failed for `{rel}`: {exc}") from exc

    def get_bytes(self, key: str) -> bytes:
        full_url, host, canonical_uri = self._object_url_parts(key)
        empty_hash = hashlib.sha256(b"").hexdigest()
        headers = self._signed_headers(
            method="GET",
            host=host,
            canonical_uri=canonical_uri,
            payload_hash=empty_hash,
        )
        req = urllib.request.Request(full_url, headers=headers, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                return resp.read()
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as exc:
            raise StorageError(f"S3/R2 GET failed for `{key}`: {exc}") from exc

    def exists(self, key: str) -> bool:
        full_url, host, canonical_uri = self._object_url_parts(key)
        empty_hash = hashlib.sha256(b"").hexdigest()
        headers = self._signed_headers(
            method="HEAD",
            host=host,
            canonical_uri=canonical_uri,
            payload_hash=empty_hash,
        )
        req = urllib.request.Request(full_url, headers=headers, method="HEAD")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_seconds):
                return True
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return False
            raise StorageError(f"S3/R2 HEAD failed for `{key}`: {exc}") from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            raise StorageError(f"S3/R2 HEAD failed for `{key}`: {exc}") from exc


def get_storage_backend() -> StorageBackend:
    """Return LocalStorageBackend (default) or S3CompatibleStorageBackend for s3/r2."""
    backend = (getattr(settings, "STORAGE_BACKEND", "local") or "local").strip().lower()
    if backend in ("s3", "r2"):
        return S3CompatibleStorageBackend()
    return LocalStorageBackend()
