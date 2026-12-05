"""Online semantic deduplication and cross-submission similarity checking."""

from __future__ import annotations

from decimal import Decimal

from django.utils import timezone

from apps.adminops.models import FlagStatus, FlagType, IntegrityFlag, OutboxOp, OutboxStatus, VectorOutbox
from apps.attempts.models import Attempt, Submission
from apps.catalog.models import Track
from apps.curriculum.models import Level
from apps.llm.contracts import GeneratedCase
from apps.llm.exceptions import LlmInvocationError
from apps.llm.gateway import LlmGateway, get_llm_gateway
from apps.llmcases.models import ServedCase
from apps.vectorstore.client import QdrantError, QdrantHttpClient, deterministic_point_id, get_qdrant_client
from apps.vectorstore.outbox import format_report_text

USER_DEDUPE_THRESHOLD = 0.85
GLOBAL_DEDUPE_THRESHOLD = 0.92
REPORT_SIMILARITY_THRESHOLD = 0.92


def is_semantically_duplicate_case(
    *,
    user,
    track: Track,
    level: Level,
    candidate: GeneratedCase,
    gateway: LlmGateway | None = None,
    qdrant: QdrantHttpClient | None = None,
) -> bool:
    """Check Qdrant case_questions for semantic similarity (0.85 per-user / 0.92 global)."""
    gw = gateway if gateway is not None else get_llm_gateway()
    client = qdrant if qdrant is not None else get_qdrant_client()
    if gw is None or client is None:
        return False

    try:
        fp = candidate.fingerprint
        query_text = (
            f"Track: {track.slug} Level: {level.number}\n"
            f"Domain: {fp.domain} Pattern: {fp.pattern} Classes: {fp.classes}\n"
            f"{candidate.scenario}\n{candidate.learner_task}"
        )
        vec = gw.embed_text(query_text)
        hits = client.search(
            "case_questions",
            vector=vec,
            query_filter={
                "must": [
                    {"key": "track_id", "match": {"value": track.id}},
                    {"key": "level", "match": {"value": level.number}},
                ]
            },
            limit=10,
            score_threshold=USER_DEDUPE_THRESHOLD,
        )
        if not hits:
            return False

        seen_case_ids = set(
            ServedCase.objects.filter(user=user).values_list("llm_case_id", flat=True)
        )
        for hit in hits:
            hit_case_id = hit.payload.get("case_id")
            if hit_case_id in seen_case_ids and hit.score >= USER_DEDUPE_THRESHOLD:
                return True
            if hit.score >= GLOBAL_DEDUPE_THRESHOLD:
                return True
        return False
    except (QdrantError, LlmInvocationError):
        return False


def record_and_check_report_similarity(
    *,
    attempt: Attempt,
    submission: Submission,
    gateway: LlmGateway | None = None,
    qdrant: QdrantHttpClient | None = None,
) -> float | None:
    """Queue submission to user_reports, flag SIMILARITY_HIGH >= 0.92 across other learners, and upsert."""
    text = format_report_text(submission.content_json or {})
    if not text.strip():
        return None

    outbox, _ = VectorOutbox.objects.update_or_create(
        collection="user_reports",
        entity_type="Submission",
        entity_id=str(submission.id),
        op=OutboxOp.UPSERT,
        defaults={
            "status": OutboxStatus.PENDING,
            "payload_json": {
                "submission_id": submission.id,
                "owner_id": attempt.user_id,
                "track_id": attempt.track_id,
                "level": attempt.level.number,
                "llm_case_id": attempt.llm_case_id or 0,
                "project_id": attempt.assignment.project_id if attempt.assignment_id else 0,
            },
        },
    )

    gw = gateway if gateway is not None else get_llm_gateway()
    client = qdrant if qdrant is not None else get_qdrant_client()
    if gw is None or client is None:
        return None

    try:
        vec = gw.embed_text(text, attempt=attempt)
        must_filters: list[dict] = []
        if attempt.llm_case_id:
            must_filters.append({"key": "llm_case_id", "match": {"value": attempt.llm_case_id}})
        elif attempt.assignment_id:
            must_filters.append({"key": "project_id", "match": {"value": attempt.assignment.project_id}})

        hits = client.search(
            "user_reports",
            vector=vec,
            query_filter={"must": must_filters} if must_filters else None,
            limit=5,
            score_threshold=REPORT_SIMILARITY_THRESHOLD,
        )
        peer_hits = [h for h in hits if h.payload.get("owner_id") != attempt.user_id]
        max_score: float | None = max((h.score for h in peer_hits), default=None)

        if max_score is not None and max_score >= REPORT_SIMILARITY_THRESHOLD:
            top_peer = max(peer_hits, key=lambda h: h.score)
            IntegrityFlag.objects.get_or_create(
                attempt=attempt,
                flag_type=FlagType.SIMILARITY_HIGH,
                status=FlagStatus.OPEN,
                defaults={
                    "user": attempt.user,
                    "similarity_score": Decimal(f"{min(max_score, 0.999):.3f}"),
                    "details_json": {
                        "matched_submission_id": top_peer.payload.get("submission_id"),
                        "matched_owner_id": top_peer.payload.get("owner_id"),
                        "threshold": REPORT_SIMILARITY_THRESHOLD,
                    },
                },
            )

        client.upsert_point(
            "user_reports",
            point_id=deterministic_point_id("user_reports", str(submission.id)),
            vector=vec,
            payload=outbox.payload_json,
        )
        outbox.status = OutboxStatus.DONE
        outbox.synced_at = timezone.now()
        outbox.save(update_fields=["status", "synced_at"])
        return max_score
    except (QdrantError, LlmInvocationError) as exc:
        outbox.tries += 1
        outbox.status = OutboxStatus.FAILED
        outbox.last_error = str(exc)[:1000]
        outbox.save(update_fields=["tries", "status", "last_error"])
        return None
