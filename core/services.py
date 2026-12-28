# Developed by FireSeed - Fueling Innovation
from __future__ import annotations

from datetime import timedelta

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from backend_core.hooks import registry
from backend_core.plugin_loader import get_plugin_config
from core.models import Booking, SessionSlot, Usuario


class BookingError(Exception):
    """Domain exception for deterministic booking rule violations."""


class BookingService:
    """
    ACID-compliant booking domain service.

    Uses `@transaction.atomic` + pessimistic row-level locking (`select_for_update`)
    to prevent race conditions (double-booking) under concurrent requests, and emits
    Microkernel lifecycle hooks so optional plugins can react without tight coupling.
    """

    @staticmethod
    def get_cancellation_limit_hours() -> int:
        core_cfg = get_plugin_config("core", {})
        return int(core_cfg.get("hours_cancellation_limit", 25))

    @classmethod
    @transaction.atomic
    def create_booking(cls, *, user_id: int, slot_id: int) -> Booking:
        # Lock user and slot rows in deterministic order to avoid deadlocks
        user = Usuario.objects.select_for_update().get(pk=user_id)
        slot = SessionSlot.objects.select_for_update().get(pk=slot_id)

        if slot.is_cancelled:
            raise BookingError("El turno se encuentra cancelado.")

        if slot.starts_at <= timezone.now():
            raise BookingError("No se puede reservar un turno que ya comenzó o finalizó.")

        if slot.booked_count >= slot.max_capacity:
            raise BookingError("No quedan cupos disponibles para este turno.")

        if Booking.objects.filter(
            user=user, slot=slot, status=Booking.Status.CONFIRMED
        ).exists():
            raise BookingError("Ya tenés una reserva activa para este turno.")

        if user.credits < 1:
            raise BookingError("No tenés créditos suficientes para reservar.")

        # Allow plugins to validate or enrich context before committing
        context = registry.execute(
            "before_booking_create",
            {"user_id": user.pk, "slot_id": slot.pk},
        )
        if context.get("blocked"):
            raise BookingError(context.get("reason", "Reserva bloqueada por política activa."))

        booking = Booking.objects.create(
            user=user,
            slot=slot,
            status=Booking.Status.CONFIRMED,
        )

        # Atomic increments/decrements via F() expressions
        SessionSlot.objects.filter(pk=slot.pk).update(booked_count=F("booked_count") + 1)
        Usuario.objects.filter(pk=user.pk).update(credits=F("credits") - 1)

        booking.refresh_from_db()

        transaction.on_commit(
            lambda: registry.emit(
                "after_booking_create",
                {
                    "booking_id": booking.pk,
                    "user_id": user.pk,
                    "user_email": user.email,
                    "slot_id": slot.pk,
                    "slot_title": slot.title,
                    "starts_at": slot.starts_at.isoformat(),
                },
            )
        )
        return booking

    @classmethod
    @transaction.atomic
    def cancel_booking(cls, *, booking_id: int, acting_user: Usuario) -> Booking:
        booking = (
            Booking.objects.select_for_update()
            .select_related("slot", "user")
            .get(pk=booking_id)
        )

        # Anti-IDOR authorization check at the domain layer
        if booking.user_id != acting_user.pk and acting_user.role != Usuario.Role.ADMIN:
            raise PermissionError("No tenés permisos para cancelar esta reserva.")

        if booking.status != Booking.Status.CONFIRMED:
            raise BookingError("Esta reserva ya fue cancelada previamente.")

        slot = SessionSlot.objects.select_for_update().get(pk=booking.slot_id)
        now = timezone.now()
        limit_hours = cls.get_cancellation_limit_hours()
        refund_deadline = slot.starts_at - timedelta(hours=limit_hours)

        refunded = now <= refund_deadline
        booking.status = (
            Booking.Status.CANCELLED_REFUND if refunded else Booking.Status.CANCELLED_LATE
        )
        booking.cancelled_at = now
        booking.save(update_fields=["status", "cancelled_at"])

        if slot.booked_count > 0:
            SessionSlot.objects.filter(pk=slot.pk).update(booked_count=F("booked_count") - 1)

        if refunded:
            Usuario.objects.filter(pk=booking.user_id).update(credits=F("credits") + 1)

        transaction.on_commit(
            lambda: registry.emit(
                "after_booking_cancel",
                {
                    "booking_id": booking.pk,
                    "user_id": booking.user_id,
                    "slot_id": slot.pk,
                    "refunded": refunded,
                    "status": booking.status,
                },
            )
        )
        return booking
