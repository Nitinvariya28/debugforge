"""Admin CRUD endpoints for tracks, levels, rubrics, and rule configurations."""

from __future__ import annotations

from django.db import transaction
from rest_framework import serializers, viewsets

from apps.adminops.models import AuditLog
from apps.catalog.models import Track
from apps.common.permissions import IsAdminRole
from apps.curriculum.models import Level, Rubric, RuleConfig


class AdminTrackSerializer(serializers.ModelSerializer):
    class Meta:
        model = Track
        fields = [
            "id",
            "slug",
            "name",
            "family",
            "track_type",
            "total_levels",
            "prerequisites_json",
            "description",
            "is_active",
            "projects_eligible_count",
        ]


class AdminLevelSerializer(serializers.ModelSerializer):
    class Meta:
        model = Level
        fields = [
            "id",
            "track",
            "rubric",
            "number",
            "stage",
            "title",
            "time_limit_seconds",
            "pass_mark_override",
            "case_source",
            "objective",
            "allowed_categories_json",
            "requires_ambiguity",
            "requires_chains",
        ]


class AdminRubricSerializer(serializers.ModelSerializer):
    class Meta:
        model = Rubric
        fields = [
            "id",
            "code",
            "version",
            "name",
            "max_words",
            "max_finding_blocks",
            "pass_mark",
            "weights_json",
            "is_active",
        ]


class AdminRuleConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = RuleConfig
        fields = ["id", "key", "version", "value_json", "description", "active_from", "is_active"]
        read_only_fields = ["version"]


class _AuditedAdminModelViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAdminRole]

    def perform_create(self, serializer):
        obj = serializer.save()
        AuditLog.objects.create(
            actor=self.request.user,
            action=f"ADMIN_CREATE_{obj.__class__.__name__.upper()}",
            target_type=obj.__class__.__name__,
            target_id=str(obj.pk),
            after_json=serializer.data,
        )

    def perform_update(self, serializer):
        obj = serializer.save()
        AuditLog.objects.create(
            actor=self.request.user,
            action=f"ADMIN_UPDATE_{obj.__class__.__name__.upper()}",
            target_type=obj.__class__.__name__,
            target_id=str(obj.pk),
            after_json=serializer.data,
        )


class AdminTrackViewSet(_AuditedAdminModelViewSet):
    queryset = Track.objects.all().order_by("slug")
    serializer_class = AdminTrackSerializer


class AdminLevelViewSet(_AuditedAdminModelViewSet):
    queryset = Level.objects.all().select_related("track", "rubric").order_by("track", "number")
    serializer_class = AdminLevelSerializer


class AdminRubricViewSet(_AuditedAdminModelViewSet):
    queryset = Rubric.objects.all().order_by("code", "-version")
    serializer_class = AdminRubricSerializer


class AdminRuleConfigViewSet(_AuditedAdminModelViewSet):
    queryset = RuleConfig.objects.all().order_by("key", "-version")
    serializer_class = AdminRuleConfigSerializer

    @transaction.atomic
    def perform_create(self, serializer):
        key = serializer.validated_data["key"]
        latest = RuleConfig.objects.filter(key=key).order_by("-version").first()
        next_ver = (latest.version + 1) if latest else 1
        RuleConfig.objects.filter(key=key, is_active=True).update(is_active=False)
        obj = serializer.save(version=next_ver, is_active=True, updated_by=self.request.user)
        AuditLog.objects.create(
            actor=self.request.user,
            action="ADMIN_UPDATE_RULE_CONFIG",
            target_type="RuleConfig",
            target_id=str(obj.pk),
            after_json={"key": key, "version": next_ver, "value_json": obj.value_json},
        )
