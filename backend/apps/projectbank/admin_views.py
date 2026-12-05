"""Admin APIs for LargeProject bank items, ReferenceFindings, and publishing."""

from __future__ import annotations

from django.db import transaction
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status, viewsets
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.adminops.models import AuditLog, OutboxOp, VectorOutbox
from apps.catalog.models import Track
from apps.common.exceptions import ApiDomainError
from apps.common.permissions import IsAdminRole
from apps.common.storage import get_storage_backend
from apps.projectbank.models import FindingOwnerType, LargeProject, ProjectStatus, ReferenceFinding
from apps.projectbank.zip_validator import validate_and_package_project_zip
from apps.vectorstore.outbox import enqueue_project_chunks


class AdminLargeProjectSerializer(serializers.ModelSerializer):
    class Meta:
        model = LargeProject
        fields = [
            "id",
            "code",
            "version",
            "folder_id",
            "title",
            "is_master",
            "tech_tags_json",
            "eligible_tracks_json",
            "stack_slugs_json",
            "framework_levels_json",
            "time_limit_hours",
            "pass_mark",
            "storage_key",
            "checksum",
            "finding_chains_json",
            "status",
        ]


class AdminReferenceFindingSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReferenceFinding
        fields = [
            "id",
            "finding_key",
            "brief_levels_json",
            "track_scope_json",
            "title",
            "category",
            "severity",
            "weight",
            "evidence_json",
            "root_cause_md",
            "accepted_fixes_md",
            "is_ambiguity_item",
            "acceptable_hypotheses_json",
        ]


class AdminProjectViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAdminRole]
    queryset = LargeProject.objects.all().order_by("code", "-version")
    serializer_class = AdminLargeProjectSerializer


class AdminProjectFindingsView(APIView):
    permission_classes = [IsAdminRole]

    @extend_schema(operation_id="admin_project_findings_list", responses={200: OpenApiTypes.OBJECT})
    def get(self, request, project_id: int):
        project = get_object_or_404(LargeProject, pk=project_id)
        qs = ReferenceFinding.objects.filter(project=project).order_by("finding_key")
        return Response({"results": AdminReferenceFindingSerializer(qs, many=True).data})

    @extend_schema(request=AdminReferenceFindingSerializer, responses={201: AdminReferenceFindingSerializer})
    def post(self, request, project_id: int):
        project = get_object_or_404(LargeProject, pk=project_id)
        serializer = AdminReferenceFindingSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        ev = serializer.validated_data.get("evidence_json") or {}
        path = ev.get("path")
        manifest = project.manifest_json or {}
        if manifest and path:
            if path not in manifest:
                raise ApiDomainError(
                    code="VALIDATION_ERROR",
                    message=f"Evidence path `{path}` not found in project manifest.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            lines = manifest[path].get("lines", 0)
            s_line = int(ev.get("start_line", 0))
            e_line = int(ev.get("end_line", 0))
            if not (1 <= s_line <= e_line <= lines):
                raise ApiDomainError(
                    code="VALIDATION_ERROR",
                    message=f"Line range {s_line}-{e_line} outside `{path}` (1..{lines}).",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

        obj = serializer.save(owner_type=FindingOwnerType.PROJECT, project=project, llm_case=None)
        return Response(AdminReferenceFindingSerializer(obj).data, status=status.HTTP_201_CREATED)


class AdminProjectFindingDetailView(APIView):
    permission_classes = [IsAdminRole]

    @extend_schema(request=AdminReferenceFindingSerializer, responses={200: AdminReferenceFindingSerializer})
    def patch(self, request, project_id: int, finding_id: int):
        obj = get_object_or_404(ReferenceFinding, pk=finding_id, project_id=project_id)
        serializer = AdminReferenceFindingSerializer(obj, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    @extend_schema(responses={204: None})
    def delete(self, request, project_id: int, finding_id: int):
        obj = get_object_or_404(ReferenceFinding, pk=finding_id, project_id=project_id)
        obj.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminProjectPublishView(APIView):
    permission_classes = [IsAdminRole]

    @extend_schema(request=OpenApiTypes.OBJECT, responses={200: OpenApiTypes.OBJECT})
    @transaction.atomic
    def post(self, request, project_id: int):
        project = get_object_or_404(LargeProject, pk=project_id)
        findings = list(ReferenceFinding.objects.filter(project=project))
        if not findings:
            raise ApiDomainError(
                code="VALIDATION_ERROR",
                message="Cannot publish project with zero reference findings.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        manifest = project.manifest_json or {}
        if manifest:
            for rf in findings:
                ev = rf.evidence_json or {}
                path = ev.get("path")
                if path not in manifest:
                    raise ApiDomainError(
                        code="VALIDATION_ERROR",
                        message=f"Finding {rf.finding_key} cites missing path `{path}`.",
                        status_code=status.HTTP_400_BAD_REQUEST,
                    )

        target_status = request.data.get("target_status", ProjectStatus.VALIDATED)
        if target_status not in (ProjectStatus.VALIDATED, ProjectStatus.FROZEN):
            target_status = ProjectStatus.VALIDATED

        project.status = target_status
        project.save(update_fields=["status"])

        counts: dict[str, int] = {}
        for proj in LargeProject.objects.filter(status__in=[ProjectStatus.VALIDATED, ProjectStatus.FROZEN]):
            for slug in proj.eligible_tracks_json or []:
                counts[slug] = counts.get(slug, 0) + 1
        for track in Track.objects.all():
            track.projects_eligible_count = counts.get(track.slug, 0)
            track.save(update_fields=["projects_eligible_count"])

        for rf in findings:
            VectorOutbox.objects.create(
                collection="reference_findings",
                entity_type="ReferenceFinding",
                entity_id=str(rf.pk),
                op=OutboxOp.UPSERT,
                payload_json={"finding_key": rf.finding_key, "project_code": project.code},
            )
        chunks_queued = enqueue_project_chunks(project)

        AuditLog.objects.create(
            actor=request.user,
            action="PUBLISH_PROJECT",
            target_type="LargeProject",
            target_id=str(project.pk),
            after_json={"status": project.status, "findings_count": len(findings), "chunks_queued": chunks_queued},
        )
        return Response(
            {
                "code": project.code,
                "version": project.version,
                "status": project.status,
                "findings_count": len(findings),
                "chunks_queued": chunks_queued,
            }
        )


class AdminProjectZipUploadView(APIView):
    permission_classes = [IsAdminRole]
    parser_classes = [MultiPartParser]

    @extend_schema(request=OpenApiTypes.BINARY, responses={200: OpenApiTypes.OBJECT})
    @transaction.atomic
    def post(self, request, project_id: int):
        project = get_object_or_404(LargeProject, pk=project_id)
        uploaded_file = request.FILES.get("file")
        if uploaded_file is None:
            raise ApiDomainError(
                code="VALIDATION_ERROR",
                message="Multipart field `file` is required.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        raw_bytes = uploaded_file.read()
        clean_zip, checksum, manifest = validate_and_package_project_zip(raw_bytes)
        storage_key = f"projects/{project.code}/v{project.version}/source.zip"
        get_storage_backend().put_bytes(storage_key, clean_zip, content_type="application/zip")

        prev = {"storage_key": project.storage_key, "checksum": project.checksum}
        project.storage_key = storage_key
        project.checksum = checksum
        project.manifest_json = manifest
        project.save(update_fields=["storage_key", "checksum", "manifest_json"])
        chunks_queued = enqueue_project_chunks(project)

        AuditLog.objects.create(
            actor=request.user,
            action="UPLOAD_PROJECT_ZIP",
            target_type="LargeProject",
            target_id=str(project.pk),
            before_json=prev,
            after_json={
                "storage_key": storage_key,
                "checksum": checksum,
                "files_count": len(manifest),
                "chunks_queued": chunks_queued,
            },
        )
        return Response(
            {
                "project_id": project.id,
                "code": project.code,
                "version": project.version,
                "storage_key": storage_key,
                "checksum": checksum,
                "files_count": len(manifest),
                "chunks_queued": chunks_queued,
            }
        )
