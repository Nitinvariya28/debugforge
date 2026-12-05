"""Serializers for user authentication and learner profile endpoints."""

from __future__ import annotations

from django.contrib.auth.password_validation import validate_password
from django.utils import timezone
from rest_framework import serializers

from apps.accounts.models import Profile, TimeAccommodation, User
from apps.catalog.models import Track


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, min_length=8)
    display_name = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")

    def validate_email(self, value: str) -> str:
        normalized = value.strip().lower()
        if User.objects.filter(email=normalized).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return normalized

    def validate_password(self, value: str) -> str:
        validate_password(value)
        return value


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)


class ProfilePatchSerializer(serializers.Serializer):
    display_name = serializers.CharField(max_length=120, required=False)
    preferred_track = serializers.SlugField(required=False, allow_null=True)

    def validate_preferred_track(self, value: str | None) -> Track | None:
        if value is None:
            return None
        track = Track.objects.filter(slug=value, is_active=True).first()
        if track is None:
            raise serializers.ValidationError("Unknown or inactive preferred_track slug.")
        return track


def serialize_user_summary(user: User) -> dict[str, object]:
    profile = getattr(user, "profile", None)
    return {
        "id": user.id,
        "email": user.email,
        "role": user.role,
        "display_name": profile.display_name if profile else "",
    }


def serialize_me(user: User) -> dict[str, object]:
    profile, _ = Profile.objects.get_or_create(user=user)
    now = timezone.now()
    accomm = (
        TimeAccommodation.objects.filter(user=user, is_active=True)
        .filter(expires_at__isnull=True)
        .order_by("-created_at")
        .first()
    )
    if accomm is None:
        accomm = (
            TimeAccommodation.objects.filter(user=user, is_active=True, expires_at__gt=now)
            .order_by("-created_at")
            .first()
        )
    return {
        "id": user.id,
        "email": user.email,
        "role": user.role,
        "display_name": profile.display_name,
        "preferred_track": profile.preferred_track.slug if profile.preferred_track else None,
        "total_xp": profile.total_xp,
        "current_streak": profile.current_streak,
        "longest_streak": profile.longest_streak,
        "active_accommodation_multiplier": f"{accomm.multiplier:.2f}" if accomm else "1.00",
    }
