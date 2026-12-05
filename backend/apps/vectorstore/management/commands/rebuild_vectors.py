"""Management command to rebuild Qdrant collections from authoritative MySQL records."""

from __future__ import annotations

from django.core.management.base import BaseCommand

from apps.vectorstore.outbox import process_vector_outbox, rebuild_all_outbox


class Command(BaseCommand):
    help = "Re-enqueue MySQL entities into VectorOutbox and optionally flush to Qdrant."

    def add_arguments(self, parser):
        parser.add_argument("--sync", action="store_true", help="Flush queued batches immediately.")
        parser.add_argument("--batch-size", type=int, default=100)

    def handle(self, *args, **options):
        queued = rebuild_all_outbox()
        self.stdout.write(self.style.SUCCESS(f"Enqueued {queued} VectorOutbox entries from MySQL."))
        if options["sync"]:
            batch_size = int(options["batch_size"])
            total_done = 0
            total_failed = 0
            while True:
                stats = process_vector_outbox(batch_size=batch_size)
                if stats.get("skipped") or stats["processed"] == 0:
                    break
                total_done += stats["done"]
                total_failed += stats["failed"]
                if stats["done"] == 0 and stats["failed"] > 0:
                    break
            self.stdout.write(self.style.SUCCESS(f"Sync complete: {total_done} done, {total_failed} failed."))
