# Developed by FireSeed - Fueling Innovation
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from backend_core.plugin_loader import get_active_plugins, get_client_config
from core.models import Booking, SessionSlot, Usuario
from core.permissions import IsAdminRole
from core.serializers import BookingSerializer, SessionSlotSerializer
from core.services import BookingError, BookingService


class HealthCheckView(APIView):
    """Public health & runtime manifest endpoint for Docker/Nginx probes."""

    permission_classes = [AllowAny]
    throttle_classes = []

    def get(self, request):
        cfg = get_client_config()
        return Response(
            {
                "status": "ok",
                "engine": "fireseed-booking-core",
                "client_id": cfg.get("client_id", "default"),
                "active_plugins": [p.split(".")[1] for p in get_active_plugins()],
                "timestamp_utc": timezone.now().isoformat(),
            }
        )


class SessionSlotListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated(), IsAdminRole()]
        return [IsAuthenticated()]

    def get(self, request):
        slots = SessionSlot.objects.filter(
            is_cancelled=False, starts_at__gt=timezone.now()
        ).order_by("starts_at")
        return Response(SessionSlotSerializer(slots, many=True).data)

    def post(self, request):
        serializer = SessionSlotSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        slot = serializer.save()
        return Response(SessionSlotSerializer(slot).data, status=status.HTTP_201_CREATED)


class BookingListCreateView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "booking"

    def get(self, request):
        qs = Booking.objects.select_related("slot").order_by("-created_at")
        if request.user.role != Usuario.Role.ADMIN:
            qs = qs.filter(user=request.user)
        return Response(BookingSerializer(qs, many=True).data)

    def post(self, request):
        slot_id = request.data.get("slot")
        if not slot_id:
            return Response({"detail": "El campo 'slot' es obligatorio."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            booking = BookingService.create_booking(user_id=request.user.pk, slot_id=int(slot_id))
        except SessionSlot.DoesNotExist:
            return Response({"detail": "Turno no encontrado."}, status=status.HTTP_404_NOT_FOUND)
        except BookingError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_409_CONFLICT)
        return Response(BookingSerializer(booking).data, status=status.HTTP_201_CREATED)


class BookingCancelView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, booking_id: int):
        try:
            booking = BookingService.cancel_booking(booking_id=booking_id, acting_user=request.user)
        except Booking.DoesNotExist:
            return Response({"detail": "Reserva no encontrada."}, status=status.HTTP_404_NOT_FOUND)
        except PermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        except BookingError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_409_CONFLICT)
        return Response(BookingSerializer(booking).data, status=status.HTTP_200_OK)
