from django.contrib import admin

from apps.gamification.models import Achievement, UserAchievement


@admin.register(Achievement)
class AchievementAdmin(admin.ModelAdmin):
    list_display = ["id", "slug", "title", "xp_reward", "is_active"]
    list_filter = ["is_active"]
    search_fields = ["slug", "title"]


@admin.register(UserAchievement)
class UserAchievementAdmin(admin.ModelAdmin):
    list_display = ["id", "user", "achievement", "attempt", "earned_at"]
    list_filter = ["achievement"]
    search_fields = ["user__email", "achievement__slug"]
    list_select_related = ["user", "achievement"]
