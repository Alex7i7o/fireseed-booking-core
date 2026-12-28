# Developed by FireSeed - Fueling Innovation
from django.apps import AppConfig


class AuditHooksPluginConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "plugins.audit_hooks.backend"
    label = "plugin_audit_hooks"

    def ready(self) -> None:
        from backend_core.hooks import registry
        from plugins.audit_hooks.backend.hooks import (
            on_booking_cancelled,
            on_booking_created,
        )

        registry.register("after_booking_create", on_booking_created)
        registry.register("after_booking_cancel", on_booking_cancelled)
