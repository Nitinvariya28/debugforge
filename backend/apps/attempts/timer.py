"""Lazy UTC deadline enforcement service replacing background cron sweeps."""

from __future__ import annotations

from datetime import datetime, timedelta
import uuid

from django.db import transaction
from django.utils import timezone

from apps.attempts.models import Attempt, AttemptStatus, ReportDraft, Submission, SubmissionSource, SubmitReason
from apps.evaluation.judge_pipeline import evaluate_submission, mark_attempt_eval_error
from apps.evaluation.prechecks import count_report_words
from apps.llm.exceptions import LlmInvocationError, LlmSchemaError
from apps.progression.services import load_rule_settings


def enforce_if_expired(attempt_id: uuid.UUID, now_utc: datetime | None = None) -> Attempt:
    """Atomically promote expired ACTIVE attempts past grace window into TIMEOUT submissions."""
    now = now_utc or timezone.now()
    rules = load_rule_settings()
    sub_to_eval: Submission | None = None

    with transaction.atomic():
        attempt = Attempt.objects.select_for_update().select_related("track", "level", "level__rubric").get(pk=attempt_id)
        if attempt.status != AttemptStatus.ACTIVE or attempt.deadline_at is None:
            return attempt

        cutoff = attempt.deadline_at + timedelta(seconds=rules.grace_seconds)
        if now <= cutoff:
            return attempt

        draft = ReportDraft.objects.filter(attempt=attempt).first()
        content = draft.content_json if draft else {"case_summary": "", "findings": []}
        sub, created = Submission.objects.get_or_create(
            attempt=attempt,
            defaults={
                "source": SubmissionSource.FORM,
                "content_json": content,
                "word_count": count_report_words(content),
                "submitted_at": attempt.deadline_at,
            },
        )
        attempt.status = AttemptStatus.SUBMITTED
        attempt.submitted_at = attempt.deadline_at
        attempt.submit_reason = SubmitReason.TIMEOUT
        attempt.active_lock_key = None
        attempt.save(update_fields=["status", "submitted_at", "submit_reason", "active_lock_key"])

        if created or not hasattr(sub, "evaluation"):
            sub_to_eval = sub

    if sub_to_eval is not None:
        try:
            evaluate_submission(attempt, sub_to_eval)
        except (LlmInvocationError, LlmSchemaError):
            mark_attempt_eval_error(attempt.id)
        attempt.refresh_from_db()

    return attempt
