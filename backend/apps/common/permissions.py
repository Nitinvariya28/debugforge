"""Role-based and object-ownership DRF permission classes."""

from __future__ import annotations

from rest_framework.permissions import BasePermission

from apps.accounts.models import UserRole


class IsAdminRole(BasePermission):
    """Restrict access strictly to authenticated ADMIN users."""

    def has_permission(self, request, view) -> bool:
        user = request.user
        return bool(user and user.is_authenticated and user.role == UserRole.ADMIN)


class IsReviewerOrAdmin(BasePermission):
    """Allow authenticated REVIEWER or ADMIN roles."""

    def has_permission(self, request, view) -> bool:
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.role in (UserRole.REVIEWER, UserRole.ADMIN)
        )


class IsAttemptOwner(BasePermission):
    """Allow object access only to the learner who created the attempt."""

    def has_object_permission(self, request, view, obj) -> bool:
        return bool(request.user and request.user.is_authenticated and obj.user_id == request.user.id)
