"""Management command to import validated Level 11+ content_bank projects into MySQL."""

from __future__ import annotations

from decimal import Decimal
import hashlib
import io
import json
from pathlib import Path
import zipfile

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.adminops.models import OutboxOp, VectorOutbox
from apps.catalog.models import Track
from apps.common.storage import get_storage_backend
from apps.projectbank.models import (
    FindingOwnerType,
    LargeProject,
    ProjectBrief,
    ReferenceFinding,
)
from apps.vectorstore.outbox import enqueue_project_chunks


def _build_problem_zip_bytes(problem_dir: Path) -> tuple[bytes, str, dict[str, dict]]:
    """Package only learner-visible problem/ files into an immutable source.zip buffer."""
    buf = io.BytesIO()
    manifest: dict[str, dict] = {}
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for file_path in sorted(p for p in problem_dir.rglob("*") if p.is_file()):
            rel_posix = file_path.relative_to(problem_dir).as_posix()
            if "__pycache__" in rel_posix or rel_posix.endswith(".pyc"):
                continue
            raw_bytes = file_path.read_bytes()
            archive.writestr(rel_posix, raw_bytes)
            line_count = len(raw_bytes.decode("utf-8", errors="replace").splitlines())
            manifest[rel_posix] = {
                "lines": max(1, line_count),
                "sha256": hashlib.sha256(raw_bytes).hexdigest(),
            }
    zip_bytes = buf.getvalue()
    zip_sha = hashlib.sha256(zip_bytes).hexdigest()
    return zip_bytes, zip_sha, manifest


class Command(BaseCommand):
    help = "Import validated content_bank projects, briefs, reference findings, and base ZIPs."

    def add_arguments(self, parser):
        parser.add_argument(
            "--project",
            type=str,
            default="",
            help="Optional specific folder_id to import (defaults to all VALIDATED projects).",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        projects_root = Path(settings.CONTENT_BANK_ROOT) / "projects"
        if not projects_root.exists():
            raise CommandError(f"Content bank directory not found: {projects_root}")

        target = options["project"].strip()
        folders = (
            [projects_root / target]
            if target
            else sorted(p for p in projects_root.iterdir() if p.is_dir())
        )

        imported_projects = 0
        imported_findings = 0

        for folder in folders:
            proj_meta_path = folder / "project.json"
            findings_path = folder / "solution" / "reference_findings.json"
            problem_dir = folder / "problem"
            if not proj_meta_path.exists() or not findings_path.exists() or not problem_dir.exists():
                raise CommandError(f"Incomplete project structure in {folder}")

            meta = json.loads(proj_meta_path.read_text(encoding="utf-8"))
            rf_doc = json.loads(findings_path.read_text(encoding="utf-8"))

            code = meta["code"]
            version = int(meta["version"])
            storage_key = f"projects/{code}/v{version}/source.zip"
            zip_bytes, checksum, manifest = _build_problem_zip_bytes(problem_dir)
            get_storage_backend().put_bytes(storage_key, zip_bytes, content_type="application/zip")

            project, _ = LargeProject.objects.update_or_create(
                code=code,
                version=version,
                defaults={
                    "folder_id": meta["folder_id"],
                    "title": meta["title"],
                    "is_master": bool(meta["is_master"]),
                    "tech_tags_json": meta.get("tech_tags", []),
                    "eligible_tracks_json": meta.get("eligible_tracks", []),
                    "stack_slugs_json": meta.get("stack_slugs", []),
                    "framework_levels_json": meta.get("framework_levels", {}),
                    "time_limit_hours": Decimal(str(meta["time_limit_hours"])),
                    "pass_mark": Decimal(str(meta["pass_mark"])),
                    "storage_key": storage_key,
                    "checksum": checksum,
                    "manifest_json": manifest,
                    "finding_chains_json": rf_doc.get("finding_chains", []),
                    "status": meta.get("status", "VALIDATED"),
                },
            )
            imported_projects += 1

            template_path = problem_dir / "REPORT_TEMPLATE.md"
            template_md = template_path.read_text(encoding="utf-8") if template_path.exists() else ""

            for lvl in meta["brief_levels"]:
                brief_path = problem_dir / "briefs" / f"L{lvl}.md"
                if not brief_path.exists():
                    raise CommandError(f"Missing brief file {brief_path}")
                ProjectBrief.objects.update_or_create(
                    project=project,
                    level_number=int(lvl),
                    defaults={
                        "brief_md": brief_path.read_text(encoding="utf-8"),
                        "report_template_md": template_md,
                    },
                )

            for item in rf_doc["findings"]:
                rf_obj, _ = ReferenceFinding.objects.update_or_create(
                    project=project,
                    finding_key=item["finding_key"],
                    defaults={
                        "owner_type": FindingOwnerType.PROJECT,
                        "llm_case": None,
                        "brief_levels_json": item["brief_levels"],
                        "track_scope_json": item["track_scope"],
                        "title": item["title"],
                        "category": item["category"],
                        "severity": item["severity"],
                        "weight": int(item["weight"]),
                        "evidence_json": item["evidence_ref"],
                        "root_cause_md": item["root_cause_md"],
                        "accepted_fixes_md": item["accepted_fixes_md"],
                        "is_ambiguity_item": bool(item["is_ambiguity_item"]),
                        "acceptable_hypotheses_json": item.get("acceptable_hypotheses", []),
                    },
                )
                imported_findings += 1
                VectorOutbox.objects.get_or_create(
                    collection="reference_findings",
                    entity_type="ReferenceFinding",
                    entity_id=str(rf_obj.pk),
                    op=OutboxOp.UPSERT,
                    defaults={
                        "payload_json": {
                            "finding_key": rf_obj.finding_key,
                            "project_code": project.code,
                            "category": rf_obj.category,
                        },
                    },
                )
            enqueue_project_chunks(project)

        self._refresh_track_eligibility_counts()

        self.stdout.write(
            self.style.SUCCESS(
                f"Imported {imported_projects} projects, {ProjectBrief.objects.count()} briefs, "
                f"{imported_findings} findings cleanly into MySQL and {settings.LOCAL_STORAGE_ROOT}."
            )
        )

    @staticmethod
    def _refresh_track_eligibility_counts() -> None:
        counts: dict[str, int] = {}
        for proj in LargeProject.objects.filter(status__in=["VALIDATED", "FROZEN"]):
            for slug in proj.eligible_tracks_json:
                counts[slug] = counts.get(slug, 0) + 1
        for track in Track.objects.all():
            track.projects_eligible_count = counts.get(track.slug, 0)
            track.save(update_fields=["projects_eligible_count"])
