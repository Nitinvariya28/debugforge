from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from apps.accounts.models import Profile, TimeAccommodation, User


class ProfileInline(admin.StackedInline):
    model = Profile
    can_delete = False
    extra = 0


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    ordering = ["-created_at"]
    list_display = ["id", "email", "role", "is_active", "is_staff", "is_superuser", "created_at"]
    list_filter = ["role", "is_active", "is_staff", "is_superuser"]
    search_fields = ["email", "profile__display_name"]
    inlines = [ProfileInline]
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Permissions", {"fields": ("role", "is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Dates", {"fields": ("last_login", "created_at")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("email", "role", "password1", "password2", "is_staff", "is_active"),
            },
        ),
    )
    readonly_fields = ["created_at", "last_login"]


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ["id", "user", "display_name", "preferred_track", "total_xp", "current_streak", "longest_streak"]
    search_fields = ["user__email", "display_name"]
    list_select_related = ["user", "preferred_track"]


@admin.register(TimeAccommodation)
class TimeAccommodationAdmin(admin.ModelAdmin):
    list_display = ["id", "user", "multiplier", "is_active", "granted_by", "expires_at", "created_at"]
    list_filter = ["multiplier", "is_active"]
    search_fields = ["user__email", "reason"]
