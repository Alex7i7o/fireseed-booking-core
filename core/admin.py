# Developed by FireSeed - Fueling Innovation
from django.contrib import admin

from core.models import Booking, SessionSlot, Usuario

admin.site.register(Usuario)
admin.site.register(SessionSlot)
admin.site.register(Booking)
