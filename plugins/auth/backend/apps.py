# Developed by FireSeed - Fueling Innovation
from django.apps import AppConfig


class AuthPluginConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "plugins.auth.backend"
    label = "plugin_auth"
