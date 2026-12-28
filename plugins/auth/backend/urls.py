# Developed by FireSeed - Fueling Innovation
from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from plugins.auth.backend.views import MeView, RegisterView

urlpatterns = [
    path("auth/register/", RegisterView.as_view(), name="plugin-auth-register"),
    path("auth/token/", TokenObtainPairView.as_view(), name="plugin-auth-token"),
    path("auth/token/refresh/", TokenRefreshView.as_view(), name="plugin-auth-refresh"),
    path("auth/me/", MeView.as_view(), name="plugin-auth-me"),
]
