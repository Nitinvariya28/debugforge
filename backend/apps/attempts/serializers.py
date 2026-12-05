"""Serializers for attempt start, draft autosave, submission, and hints."""

from __future__ import annotations

from rest_framework import serializers


class StartAttemptSerializer(serializers.Serializer):
    track = serializers.SlugField(max_length=50)
    level_number = serializers.IntegerField(min_value=1, max_value=15)


class DraftSaveSerializer(serializers.Serializer):
    version = serializers.IntegerField(min_value=1)
    content_json = serializers.DictField()


class SubmitAttemptSerializer(serializers.Serializer):
    source = serializers.ChoiceField(choices=["FORM", "UPLOAD"], default="FORM")
    content_json = serializers.DictField()
    upload_key = serializers.CharField(required=False, allow_null=True, allow_blank=True, default=None)


class HintRequestSerializer(serializers.Serializer):
    question = serializers.CharField(max_length=500, allow_blank=False)
