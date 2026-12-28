# Developed by FireSeed - Fueling Innovation
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.permissions import IsAdminRole
from plugins.audit_hooks.backend.models import AuditEvent


class AuditEventListView(APIView):
    permission_classes = [IsAuthenticated, IsAdminRole]

    def get(self, request):
        events = AuditEvent.objects.all()[:50]
        data = [
            {
                "id": e.pk,
                "event_type": e.event_type,
                "payload": e.payload,
                "created_at": e.created_at.isoformat(),
            }
            for e in events
        ]
        return Response(data)
