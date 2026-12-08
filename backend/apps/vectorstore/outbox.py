"""Transactional VectorOutbox processor, project chunking, and rebuild helpers."""

from __future__ import annotations

import hashlib
import io
from pathlib import Path
from typing import Any
import zipfile

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.adminops.models import OutboxOp, OutboxStatus, VectorOutbox
from apps.attempts.models import Submission
from apps.common.storage import StorageError, get_storage_backend
from apps.llm.exceptions import LlmInvocationError
from apps.llm.gateway import LlmGateway, get_llm_gateway
from apps.llmcases.models import LlmCase, LlmCaseStatus
from apps.projectbank.models import LargeProject, ProjectStatus, ReferenceFinding
from apps.vectorstore.client import QdrantError, QdrantHttpClient, deterministic_point_id, get_qdrant_client

LANGUAGE_BY_EXT = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".sql": "sql",
    ".md": "markdown",
    ".json": "json",
    ".html": "html",
    ".css": "css",
    ".java": "java",
    ".cpp": "cpp",
    ".h": "cpp",
}


def format_report_text(content_json: dict[str, Any]) -> str:
    """Serialize non-PII learner report text for semantic indexing and similarity checks."""
    parts = [str(content_json.get("case_summary") or "").strip()]
    for finding in content_json.get("findings") or []:
        parts.append(
            " | ".join(
                str(finding.get(k) or "").strip()
                for k in ("title", "severity", "location", "root_cause", "expected_vs_actual", "impact", "correction", "prevention")
                if finding.get(k)
            )
        )
    for chain in content_json.get("finding_chains") or []:
        parts.append(str(chain))
    return "\n".join(p for p in parts if p)


def build_outbox_document(entry: VectorOutbox) -> tuple[str, dict[str, Any]]:
    """Build embeddable text and indexed payload for a VectorOutbox record."""
    col = entry.collection
    payload = dict(entry.payload_json or {})

    if col == "case_questions":
        case = LlmCase.objects.select_related("track", "level").get(pk=int(entry.entity_id))
        fp = case.fingerprint_json or {}
        text = (
            f"Track: {case.track.slug} Level: {case.level.number}\n"
            f"Domain: {fp.get('domain', '')} Pattern: {fp.get('pattern', '')} Classes: {fp.get('classes', [])}\n"
            f"{case.scenario_md}\n{case.learner_task_md}"
        )
        return text, {
            "case_id": case.id,
            "track_id": case.track_id,
            "level": case.level.number,
            "status": case.status,
            "fingerprint": fp,
        }

    if col == "case_solutions":
        case = LlmCase.objects.select_related("level").get(pk=int(entry.entity_id))
        return case.reference_solution_md, {
            "case_id": case.id,
            "track_id": case.track_id,
            "level": case.level.number,
        }

    if col == "reference_findings":
        rf = ReferenceFinding.objects.get(pk=int(entry.entity_id))
        ev = rf.evidence_json or {}
        text = (
            f"{rf.finding_key} [{rf.severity} / {rf.category}]: {rf.title}\n"
            f"Evidence: {ev.get('path', '')}:{ev.get('start_line', '')}-{ev.get('end_line', '')}\n"
            f"Root cause: {rf.root_cause_md}"
        )
        owner_id = rf.project_id if rf.project_id is not None else rf.llm_case_id
        return text, {
            "finding_id": rf.id,
            "owner_type": rf.owner_type,
            "owner_id": owner_id,
            "brief_levels": rf.brief_levels_json,
            "category": rf.category,
            "severity": rf.severity,
        }

    if col == "project_chunks":
        text = str(payload.get("text") or "")
        meta = {k: v for k, v in payload.items() if k != "text"}
        return text, meta

    if col == "user_reports":
        sub = Submission.objects.select_related("attempt", "attempt__level").get(pk=int(entry.entity_id))
        att = sub.attempt
        text = format_report_text(sub.content_json or {})
        return text, {
            "submission_id": sub.id,
            "owner_id": att.user_id,
            "track_id": att.track_id,
            "level": att.level.number,
            "case_kind": att.case_kind,
            "llm_case_id": att.llm_case_id or 0,
            "project_id": att.assignment.project_id if att.assignment_id else 0,
        }

    return str(payload.get("text") or entry.entity_id), payload


def enqueue_project_chunks(project: LargeProject, chunk_lines: int = 60) -> int:
    """Split problem ZIP text files into ~60-line VectorOutbox entries for Qdrant indexing."""
    try:
        zip_bytes = get_storage_backend().get_bytes(project.storage_key)
    except StorageError:
        return 0

    queued = 0
    with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            rel = info.filename.replace("\\", "/")
            if rel.startswith("solution/") or "reference_findings" in rel:
                continue
            ext = Path(rel).suffix.lower()
            language = LANGUAGE_BY_EXT.get(ext)
            if not language:
                continue
            lines = zf.read(info.filename).decode("utf-8", errors="replace").splitlines()
            if not lines:
                continue
            for start_idx in range(0, len(lines), chunk_lines):
                chunk = lines[start_idx : start_idx + chunk_lines]
                start_line = start_idx + 1
                end_line = start_idx + len(chunk)
                raw_entity_id = f"{project.id}:{rel}:{start_line}"
                entity_id = (
                    raw_entity_id
                    if len(raw_entity_id) <= 64
                    else hashlib.sha256(raw_entity_id.encode("utf-8")).hexdigest()[:64]
                )
                VectorOutbox.objects.update_or_create(
                    collection="project_chunks",
                    entity_type="ProjectChunk",
                    entity_id=entity_id,
                    op=OutboxOp.UPSERT,
                    defaults={
                        "status": OutboxStatus.PENDING,
                        "payload_json": {
                            "project_id": project.id,
                            "version": project.version,
                            "path": rel,
                            "start_line": start_line,
                            "end_line": end_line,
                            "language": language,
                            "text": f"// {rel}:{start_line}-{end_line}\n" + "\n".join(chunk),
                        },
                    },
                )
                queued += 1
    return queued


def process_vector_outbox(
    *,
    batch_size: int = 50,
    client: QdrantHttpClient | None = None,
    gateway: LlmGateway | None = None,
    max_tries: int = 5,
) -> dict[str, int]:
    """Process PENDING / retryable FAILED VectorOutbox items idempotently."""
    qdrant = client if client is not None else get_qdrant_client()
    gw = gateway if gateway is not None else get_llm_gateway()
    if qdrant is None or gw is None:
        return {"processed": 0, "done": 0, "failed": 0, "skipped": 1}

    stats = {"processed": 0, "done": 0, "failed": 0}
    with transaction.atomic():
        entries = list(
            VectorOutbox.objects.select_for_update()
            .filter(
                Q(status=OutboxStatus.PENDING)
                | Q(status=OutboxStatus.FAILED, tries__lt=max_tries)
            )
            .order_by("created_at")[:batch_size]
        )

    for entry in entries:
        stats["processed"] += 1
        point_id = deterministic_point_id(entry.collection, entry.entity_id)
        try:
            if entry.op == OutboxOp.DELETE:
                qdrant.delete_point(entry.collection, point_id=point_id)
            else:
                text, payload = build_outbox_document(entry)
                if not text.strip():
                    raise ValueError(f"Empty text document for {entry.collection}:{entry.entity_id}")
                vec = gw.embed_text(text)
                qdrant.upsert_point(
                    entry.collection,
                    point_id=point_id,
                    vector=vec,
                    payload=payload,
                )
            entry.status = OutboxStatus.DONE
            entry.last_error = ""
            entry.synced_at = timezone.now()
            entry.save(update_fields=["status", "last_error", "synced_at"])
            stats["done"] += 1
        except (QdrantError, LlmInvocationError, ValueError, Exception) as exc:
            entry.tries += 1
            entry.status = OutboxStatus.FAILED
            entry.last_error = str(exc)[:1000]
            entry.save(update_fields=["tries", "status", "last_error"])
            stats["failed"] += 1

    return stats


def rebuild_all_outbox() -> int:
    """Re-enqueue active cases, findings, project chunks, and submissions for vector rebuild."""
    queued = 0
    for case in LlmCase.objects.filter(status__in=[LlmCaseStatus.ACTIVE, LlmCaseStatus.RESERVE]):
        for col in ("case_questions", "case_solutions"):
            VectorOutbox.objects.update_or_create(
                collection=col,
                entity_type="LlmCase",
                entity_id=str(case.id),
                op=OutboxOp.UPSERT,
                defaults={"status": OutboxStatus.PENDING, "payload_json": {"case_id": case.id}},
            )
            queued += 1

    for rf in ReferenceFinding.objects.all():
        VectorOutbox.objects.update_or_create(
            collection="reference_findings",
            entity_type="ReferenceFinding",
            entity_id=str(rf.id),
            op=OutboxOp.UPSERT,
            defaults={"status": OutboxStatus.PENDING, "payload_json": {"finding_key": rf.finding_key}},
        )
        queued += 1

    for proj in LargeProject.objects.filter(status__in=[ProjectStatus.VALIDATED, ProjectStatus.FROZEN]):
        queued += enqueue_project_chunks(proj)

    for sub in Submission.objects.all():
        VectorOutbox.objects.update_or_create(
            collection="user_reports",
            entity_type="Submission",
            entity_id=str(sub.id),
            op=OutboxOp.UPSERT,
            defaults={"status": OutboxStatus.PENDING, "payload_json": {"submission_id": sub.id}},
        )
        queued += 1

    return queued
