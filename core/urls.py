# Developed by FireSeed - Fueling Innovation
from django.urls import path

from core.views import (
    BookingCancelView,
    BookingListCreateView,
    HealthCheckView,
    SessionSlotListCreateView,
)

urlpatterns = [
    path("health/", HealthCheckView.as_view(), name="core-health"),
    path("slots/", SessionSlotListCreateView.as_view(), name="slot-list-create"),
    path("bookings/", BookingListCreateView.as_view(), name="booking-list-create"),
    path("bookings/<int:booking_id>/cancel/", BookingCancelView.as_view(), name="booking-cancel"),
]
