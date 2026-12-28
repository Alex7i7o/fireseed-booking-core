# Developed by FireSeed - Fueling Innovation
from typing import Any

from plugins.audit_hooks.backend.models import AuditEvent


def on_booking_created(payload: dict[str, Any]) -> None:
    AuditEvent.objects.create(event_type="booking.created", payload=payload)


def on_booking_cancelled(payload: dict[str, Any]) -> None:
    AuditEvent.objects.create(event_type="booking.cancelled", payload=payload)
