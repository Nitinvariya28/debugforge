"""Qdrant REST HTTP client (768-dim Cosine collections, deterministic UUIDv5 point IDs)."""

from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Any
import urllib.error
import urllib.request
import uuid

from django.conf import settings


class QdrantError(RuntimeError):
    """Raised on Qdrant transport, schema, or HTTP failures."""


@dataclass(frozen=True)
class VectorHit:
    point_id: str
    score: float
    payload: dict[str, Any]


COLLECTION_SPECS: dict[str, dict[str, str]] = {
    "case_questions": {
        "case_id": "integer",
        "track_id": "integer",
        "level": "integer",
        "status": "keyword",
    },
    "case_solutions": {
        "case_id": "integer",
        "track_id": "integer",
        "level": "integer",
    },
    "reference_findings": {
        "finding_id": "integer",
        "owner_type": "keyword",
        "category": "keyword",
        "severity": "keyword",
    },
    "project_chunks": {
        "project_id": "integer",
        "version": "integer",
        "path": "keyword",
        "language": "keyword",
    },
    "user_reports": {
        "submission_id": "integer",
        "owner_id": "integer",
        "track_id": "integer",
        "level": "integer",
        "case_kind": "keyword",
        "llm_case_id": "integer",
        "project_id": "integer",
    },
    "learning_notes": {
        "track_id": "integer",
        "category": "keyword",
    },
}


def deterministic_point_id(collection: str, entity_id: str, version: str = "v1") -> str:
    """Return idempotent UUIDv5 point ID matching DebugForge Qdrant conventions."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"debugforge:{collection}:{entity_id}:{version}"))


class QdrantHttpClient:
    """Minimal dependency-free Qdrant HTTP REST API wrapper."""

    def __init__(
        self,
        *,
        base_url: str | None = None,
        api_key: str | None = None,
        collection_prefix: str | None = None,
        timeout_seconds: int | None = None,
    ) -> None:
        self.base_url = (base_url if base_url is not None else settings.QDRANT_URL).strip().rstrip("/")
        self.api_key = (api_key if api_key is not None else settings.QDRANT_API_KEY).strip()
        self.prefix = (collection_prefix or settings.QDRANT_COLLECTION_PREFIX).strip() or "debugforge"
        self.timeout_seconds = timeout_seconds or int(getattr(settings, "QDRANT_TIMEOUT_SECONDS", 5))
        self._ensured: set[str] = set()

    def collection_name(self, logical_name: str, version: str = "v1") -> str:
        return f"{self.prefix}_{logical_name}_{version}"

    def _request(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        if not self.base_url:
            raise QdrantError("QDRANT_URL is not configured.")
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["api-key"] = self.api_key
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(f"{self.base_url}{path}", data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            err = exc.read().decode("utf-8", errors="ignore")[:300]
            raise QdrantError(f"Qdrant HTTP {exc.code}: {err}") from exc
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise QdrantError(f"Qdrant transport failure: {exc}") from exc

    def ensure_collection(self, logical_name: str, *, dimension: int | None = None) -> str:
        col = self.collection_name(logical_name)
        if col in self._ensured:
            return col
        dim = dimension or int(getattr(settings, "EMBEDDING_DIMENSION", 768))
        try:
            self._request("GET", f"/collections/{col}")
        except QdrantError as exc:
            if "HTTP 404" not in str(exc):
                raise
            self._request(
                "PUT",
                f"/collections/{col}",
                {"vectors": {"size": dim, "distance": "Cosine"}},
            )
            for field_name, field_schema in COLLECTION_SPECS.get(logical_name, {}).items():
                self._request(
                    "PUT",
                    f"/collections/{col}/index",
                    {"field_name": field_name, "field_schema": field_schema},
                )
        self._ensured.add(col)
        return col

    def upsert_point(
        self,
        logical_name: str,
        *,
        point_id: str,
        vector: list[float],
        payload: dict[str, Any],
    ) -> None:
        col = self.ensure_collection(logical_name, dimension=len(vector))
        self._request(
            "PUT",
            f"/collections/{col}/points?wait=true",
            {"points": [{"id": point_id, "vector": vector, "payload": payload}]},
        )

    def delete_point(self, logical_name: str, *, point_id: str) -> None:
        col = self.ensure_collection(logical_name)
        self._request(
            "POST",
            f"/collections/{col}/points/delete?wait=true",
            {"points": [point_id]},
        )

    def search(
        self,
        logical_name: str,
        *,
        vector: list[float],
        query_filter: dict[str, Any] | None = None,
        limit: int = 5,
        score_threshold: float | None = None,
    ) -> list[VectorHit]:
        col = self.ensure_collection(logical_name, dimension=len(vector))
        body: dict[str, Any] = {
            "vector": vector,
            "limit": limit,
            "with_payload": True,
        }
        if query_filter:
            body["filter"] = query_filter
        if score_threshold is not None:
            body["score_threshold"] = score_threshold
        resp = self._request("POST", f"/collections/{col}/points/search", body)
        hits = []
        for item in resp.get("result") or []:
            hits.append(
                VectorHit(
                    point_id=str(item.get("id", "")),
                    score=float(item.get("score", 0.0)),
                    payload=dict(item.get("payload") or {}),
                )
            )
        return hits


def get_qdrant_client() -> QdrantHttpClient | None:
    """Return configured QdrantHttpClient when QDRANT_URL is set, else None."""
    if getattr(settings, "QDRANT_URL", "").strip():
        return QdrantHttpClient()
    return None
