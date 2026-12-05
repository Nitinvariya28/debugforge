"""Authentication and current-user profile views."""

from __future__ import annotations

from django.conf import settings
from django.contrib.auth import authenticate
from django.db import transaction
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.cookies import clear_refresh_cookie, set_refresh_cookie
from apps.accounts.models import Profile, User
from apps.accounts.serializers import (
    LoginSerializer,
    ProfilePatchSerializer,
    RegisterSerializer,
    serialize_me,
    serialize_user_summary,
)
from apps.common.exceptions import ApiDomainError
from apps.common.throttles import LoginIPThrottle


class RegisterView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [LoginIPThrottle]
    serializer_class = RegisterSerializer

    @extend_schema(request=RegisterSerializer, responses={201: OpenApiTypes.OBJECT})
    @transaction.atomic
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        user = User.objects.create_user(email=data["email"], password=data["password"])
        Profile.objects.create(user=user, display_name=data.get("display_name", ""))

        refresh = RefreshToken.for_user(user)
        response = Response(
            {"access": str(refresh.access_token), "user": serialize_user_summary(user)},
            status=status.HTTP_201_CREATED,
        )
        return set_refresh_cookie(response, str(refresh))


class LoginView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [LoginIPThrottle]
    serializer_class = LoginSerializer

    @extend_schema(request=LoginSerializer, responses={200: OpenApiTypes.OBJECT})
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"].strip().lower()
        password = serializer.validated_data["password"]

        user = authenticate(request=request, username=email, password=password)
        if user is None or not user.is_active:
            raise ApiDomainError(
                code="AUTHENTICATION_FAILED",
                message="Invalid email or password.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        Profile.objects.get_or_create(user=user)
        refresh = RefreshToken.for_user(user)
        response = Response(
            {"access": str(refresh.access_token), "user": serialize_user_summary(user)},
            status=status.HTTP_200_OK,
        )
        return set_refresh_cookie(response, str(refresh))


class RefreshView(APIView):
    permission_classes = [permissions.AllowAny]

    @extend_schema(request=None, responses={200: OpenApiTypes.OBJECT})
    def post(self, request):
        raw_refresh = request.COOKIES.get(settings.REFRESH_COOKIE_NAME)
        if not raw_refresh:
            raise ApiDomainError(
                code="AUTHENTICATION_FAILED",
                message="Refresh cookie missing.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )
        try:
            old_refresh = RefreshToken(raw_refresh)
            user_id = old_refresh["user_id"]
            user = User.objects.get(pk=user_id, is_active=True)
            old_refresh.blacklist()
            new_refresh = RefreshToken.for_user(user)
        except (TokenError, User.DoesNotExist, KeyError) as exc:
            resp = Response(
                {
                    "error": {
                        "code": "AUTHENTICATION_FAILED",
                        "message": "Invalid or expired refresh token.",
                        "details": {},
                    }
                },
                status=status.HTTP_401_UNAUTHORIZED,
            )
            clear_refresh_cookie(resp)
            if isinstance(exc, Exception):
                return resp
            raise

        response = Response({"access": str(new_refresh.access_token)}, status=status.HTTP_200_OK)
        return set_refresh_cookie(response, str(new_refresh))


class LogoutView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(request=None, responses={204: None})
    def post(self, request):
        raw_refresh = request.COOKIES.get(settings.REFRESH_COOKIE_NAME)
        if raw_refresh:
            try:
                RefreshToken(raw_refresh).blacklist()
            except TokenError:
                pass
        response = Response(status=status.HTTP_204_NO_CONTENT)
        return clear_refresh_cookie(response)


class MeView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        return Response(serialize_me(request.user), status=status.HTTP_200_OK)

    @extend_schema(request=ProfilePatchSerializer, responses={200: OpenApiTypes.OBJECT})
    def patch(self, request):
        disallowed = {"role", "total_xp", "multiplier", "is_staff", "is_superuser"}
        bad_fields = sorted(disallowed.intersection(request.data.keys()))
        if bad_fields:
            raise ApiDomainError(
                code="VALIDATION_ERROR",
                message="Protected account fields cannot be modified.",
                status_code=status.HTTP_400_BAD_REQUEST,
                details={"forbidden_fields": bad_fields},
            )

        serializer = ProfilePatchSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        profile, _ = Profile.objects.get_or_create(user=request.user)
        if "display_name" in serializer.validated_data:
            profile.display_name = serializer.validated_data["display_name"]
        if "preferred_track" in serializer.validated_data:
            profile.preferred_track = serializer.validated_data["preferred_track"]
        profile.save()
        return Response(serialize_me(request.user), status=status.HTTP_200_OK)
