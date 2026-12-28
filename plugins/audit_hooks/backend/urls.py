# Developed by FireSeed - Fueling Innovation
from django.urls import path

from plugins.audit_hooks.backend.views import AuditEventListView

urlpatterns = [
    path("audit/events/", AuditEventListView.as_view(), name="plugin-audit-events"),
]
