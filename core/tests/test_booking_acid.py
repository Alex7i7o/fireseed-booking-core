# Developed by FireSeed - Fueling Innovation
from datetime import timedelta

from django.test import TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from core.models import Booking, SessionSlot, Usuario
from core.services import BookingError, BookingService
from plugins.audit_hooks.backend.models import AuditEvent


class BookingACIDAndSecurityTests(TransactionTestCase):
    def setUp(self):
        self.admin = Usuario.objects.create_superuser(
            email="admin@fireseed.tech", password="StrongPassword123!"
        )
        self.alice = Usuario.objects.create_user(
            email="alice@example.com", password="StrongPassword123!", credits=3
        )
        self.bob = Usuario.objects.create_user(
            email="bob@example.com", password="StrongPassword123!", credits=3
        )
        self.slot = SessionSlot.objects.create(
            title="Sesión Demo Reformer",
            starts_at=timezone.now() + timedelta(hours=48),
            max_capacity=1,
        )

    def test_create_booking_decrements_credits_increments_capacity_and_fires_audit_hook(self):
        booking = BookingService.create_booking(user_id=self.alice.pk, slot_id=self.slot.pk)

        self.alice.refresh_from_db()
        self.slot.refresh_from_db()

        self.assertEqual(booking.status, Booking.Status.CONFIRMED)
        self.assertEqual(self.alice.credits, 2)
        self.assertEqual(self.slot.booked_count, 1)
        self.assertEqual(self.slot.spots_available, 0)
        # Verify decoupled audit_hooks plugin reacted via HookRegistry on_commit
        self.assertTrue(
            AuditEvent.objects.filter(
                event_type="booking.created", payload__booking_id=booking.pk
            ).exists()
        )

    def test_cannot_overbook_when_slot_reaches_max_capacity(self):
        BookingService.create_booking(user_id=self.alice.pk, slot_id=self.slot.pk)

        with self.assertRaises(BookingError):
            BookingService.create_booking(user_id=self.bob.pk, slot_id=self.slot.pk)

        self.slot.refresh_from_db()
        self.bob.refresh_from_db()
        self.assertEqual(self.slot.booked_count, 1)
        self.assertEqual(self.bob.credits, 3)

    def test_cannot_double_book_same_user_in_same_slot(self):
        slot_multi = SessionSlot.objects.create(
            title="Sesión Multi Cupo",
            starts_at=timezone.now() + timedelta(hours=48),
            max_capacity=5,
        )
        BookingService.create_booking(user_id=self.alice.pk, slot_id=slot_multi.pk)

        with self.assertRaises(BookingError):
            BookingService.create_booking(user_id=self.alice.pk, slot_id=slot_multi.pk)

    def test_cancellation_before_25h_window_refunds_credit(self):
        booking = BookingService.create_booking(user_id=self.alice.pk, slot_id=self.slot.pk)
        cancelled = BookingService.cancel_booking(booking_id=booking.pk, acting_user=self.alice)

        self.alice.refresh_from_db()
        self.slot.refresh_from_db()
        self.assertEqual(cancelled.status, Booking.Status.CANCELLED_REFUND)
        self.assertEqual(self.alice.credits, 3)
        self.assertEqual(self.slot.booked_count, 0)

    def test_cancellation_inside_25h_window_consumes_credit_and_frees_spot(self):
        soon_slot = SessionSlot.objects.create(
            title="Sesión Próxima",
            starts_at=timezone.now() + timedelta(hours=10),
            max_capacity=2,
        )
        booking = BookingService.create_booking(user_id=self.alice.pk, slot_id=soon_slot.pk)
        cancelled = BookingService.cancel_booking(booking_id=booking.pk, acting_user=self.alice)

        self.alice.refresh_from_db()
        soon_slot.refresh_from_db()
        self.assertEqual(cancelled.status, Booking.Status.CANCELLED_LATE)
        self.assertEqual(self.alice.credits, 2)  # Credit NOT refunded
        self.assertEqual(soon_slot.booked_count, 0)  # Spot freed for waitlist

    def test_anti_idor_user_cannot_cancel_another_users_booking(self):
        booking = BookingService.create_booking(user_id=self.alice.pk, slot_id=self.slot.pk)

        with self.assertRaises(PermissionError):
            BookingService.cancel_booking(booking_id=booking.pk, acting_user=self.bob)

    def test_api_jwt_auth_and_booking_flow(self):
        client = APIClient()
        token_resp = client.post(
            "/api/auth/token/",
            {"email": "alice@example.com", "password": "StrongPassword123!"},
            format="json",
        )
        self.assertEqual(token_resp.status_code, 200)
        access = token_resp.data["access"]

        client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        create_resp = client.post("/api/bookings/", {"slot": self.slot.pk}, format="json")
        self.assertEqual(create_resp.status_code, 201)

        # Non-admin must receive 403 on admin-only audit plugin endpoint
        audit_resp = client.get("/api/audit/events/")
        self.assertEqual(audit_resp.status_code, 403)
