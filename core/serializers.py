# Developed by FireSeed - Fueling Innovation
from rest_framework import serializers

from core.models import Booking, SessionSlot, Usuario


class UsuarioSerializer(serializers.ModelSerializer):
    class Meta:
        model = Usuario
        fields = ["id", "email", "first_name", "last_name", "role", "credits", "created_at"]
        read_only_fields = ["id", "role", "credits", "created_at"]


class SessionSlotSerializer(serializers.ModelSerializer):
    spots_available = serializers.IntegerField(read_only=True)

    class Meta:
        model = SessionSlot
        fields = [
            "id",
            "title",
            "starts_at",
            "duration_minutes",
            "max_capacity",
            "booked_count",
            "spots_available",
            "is_cancelled",
        ]
        read_only_fields = ["id", "booked_count", "spots_available"]


class BookingSerializer(serializers.ModelSerializer):
    slot_detail = SessionSlotSerializer(source="slot", read_only=True)

    class Meta:
        model = Booking
        fields = ["id", "user", "slot", "slot_detail", "status", "created_at", "cancelled_at"]
        read_only_fields = ["id", "user", "status", "created_at", "cancelled_at"]
