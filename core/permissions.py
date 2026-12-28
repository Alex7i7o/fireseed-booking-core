# Developed by FireSeed - Fueling Innovation
from rest_framework.permissions import BasePermission

from core.models import Usuario


class IsAdminRole(BasePermission):
    """Allow access only to authenticated users with ADMIN role."""

    def has_permission(self, request, view) -> bool:
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == Usuario.Role.ADMIN
        )


class IsOwnerOrAdmin(BasePermission):
    """Object-level anti-IDOR permission: only the resource owner or ADMIN."""

    def has_object_permission(self, request, view, obj) -> bool:
        if not request.user or not request.user.is_authenticated:
            return False
        if request.user.role == Usuario.Role.ADMIN:
            return True
        return getattr(obj, "user_id", None) == request.user.pk
