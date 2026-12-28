# Developed by FireSeed - Fueling Innovation
from django.contrib import admin
from django.urls import include, path

from .plugin_loader import get_plugin_urls

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("core.urls")),
]

# Dynamic Microkernel URL injection for active plugins
for route_prefix, url_module in get_plugin_urls():
    urlpatterns.append(path(route_prefix, include(url_module)))
