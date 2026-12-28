# Developed by FireSeed - Fueling Innovation
from django.db import models


class AuditEvent(models.Model):
    event_type = models.CharField(max_length=64, db_index=True)
    payload = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"[{self.event_type}] @ {self.created_at.isoformat()}"
