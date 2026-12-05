"""Reviewer/Admin URL routes for L1-L10 LLM cases."""

from django.urls import path

from apps.llmcases.admin_views import AdminCaseListView, AdminCasePromoteView

urlpatterns = [
    path("admin/cases", AdminCaseListView.as_view(), name="admin-cases"),
    path("admin/cases/<int:case_id>/promote", AdminCasePromoteView.as_view(), name="admin-case-promote"),
]
