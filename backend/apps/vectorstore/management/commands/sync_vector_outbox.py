"""Management command to flush PENDING/retryable VectorOutbox records to Qdrant."""

from __future__ import annotations

from django.core.management.base import BaseCommand

from apps.vectorstore.outbox import process_vector_outbox


class Command(BaseCommand):
    help = "Sync PENDING VectorOutbox records to Qdrant using configured LLM embeddings."

    def add_arguments(self, parser):
        parser.add_argument("--batch-size", type=int, default=50)

    def handle(self, *args, **options):
        stats = process_vector_outbox(batch_size=int(options["batch_size"]))
        if stats.get("skipped"):
            self.stdout.write(
                self.style.WARNING("QDRANT_URL or LLM API key not configured; skipped outbox sync.")
            )
            return
        self.stdout.write(
            self.style.SUCCESS(
                f"Processed {stats['processed']} outbox items: {stats['done']} done, {stats['failed']} failed."
            )
        )
