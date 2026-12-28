# Developed by FireSeed - Fueling Innovation
from __future__ import annotations

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.db.models import F, Q


class UsuarioManager(BaseUserManager):
    def create_user(self, email: str, password: str | None = None, **extra_fields):
        if not email:
            raise ValueError("El email es obligatorio.")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email: str, password: str | None = None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("role", Usuario.Role.ADMIN)
        return self.create_user(email, password, **extra_fields)


class Usuario(AbstractBaseUser, PermissionsMixin):
    class Role(models.TextChoices):
        ADMIN = "ADMIN", "Administrador"
        INSTRUCTOR = "INSTRUCTOR", "Instructor"
        CLIENT = "CLIENT", "Cliente"

    email = models.EmailField(unique=True)
    first_name = models.CharField(max_length=100, blank=True)
    last_name = models.CharField(max_length=100, blank=True)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.CLIENT)
    credits = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    deleted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = UsuarioManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: list[str] = []

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.email} ({self.role})"


class SessionSlot(models.Model):
    """
    Physical or logical bookable time slot protected by DB-level CheckConstraints
    so `booked_count` can never exceed `max_capacity`.
    """

    title = models.CharField(max_length=150)
    starts_at = models.DateTimeField(db_index=True)
    duration_minutes = models.PositiveIntegerField(default=60)
    max_capacity = models.PositiveIntegerField(default=5)
    booked_count = models.PositiveIntegerField(default=0)
    is_cancelled = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["starts_at"]
        constraints = [
            models.CheckConstraint(
                check=Q(booked_count__lte=F("max_capacity")),
                name="slot_booked_lte_max_capacity",
            ),
            models.CheckConstraint(
                check=Q(max_capacity__gte=1),
                name="slot_min_capacity_one",
            ),
        ]

    @property
    def spots_available(self) -> int:
        return max(0, self.max_capacity - self.booked_count)

    def __str__(self) -> str:
        return f"{self.title} @ {self.starts_at.isoformat()} ({self.booked_count}/{self.max_capacity})"


class Booking(models.Model):
    class Status(models.TextChoices):
        CONFIRMED = "CONFIRMED", "Confirmada"
        CANCELLED_REFUND = "CANCELLED_REFUND", "Cancelada con Reintegro"
        CANCELLED_LATE = "CANCELLED_LATE", "Cancelada Fuera de Término"

    user = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name="bookings")
    slot = models.ForeignKey(SessionSlot, on_delete=models.CASCADE, related_name="bookings")
    status = models.CharField(max_length=25, choices=Status.choices, default=Status.CONFIRMED)
    created_at = models.DateTimeField(auto_now_add=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "slot"],
                condition=Q(status="CONFIRMED"),
                name="unique_active_booking_per_user_slot",
            )
        ]

    def __str__(self) -> str:
        return f"Booking #{self.pk} - {self.user.email} -> Slot #{self.slot_id} ({self.status})"
