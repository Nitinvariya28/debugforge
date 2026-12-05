"""Management command to audit and repair DebugForge database consistency."""

from __future__ import annotations

import json

from django.core.management.base import BaseCommand

from apps.adminops.consistency import audit_database_issues, reconcile_database_consistency


class Command(BaseCommand):
    help = "Audit and reconcile DebugForge cross-table consistency (XP ledger, attempt locks, progress, counts)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--check-only",
            action="store_true",
            help="Only report inconsistencies without modifying the database.",
        )

    def handle(self, *args, **options):
        if options["check_only"]:
            audit = audit_database_issues()
            self.stdout.write(json.dumps(audit, indent=2))
            return

        result = reconcile_database_consistency()
        self.stdout.write(self.style.SUCCESS(json.dumps(result, indent=2)))
