# Developed by FireSeed - Fueling Innovation
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent


def get_client_config_path() -> Path:
    """Resolve the active client-config.json path via env override or default."""
    env_path = os.environ.get("CLIENT_CONFIG_PATH")
    if env_path:
        return Path(env_path)
    return BASE_DIR / "config" / "client-config.json"


def get_client_config() -> dict[str, Any]:
    """Load the declarative client configuration JSON (fail-safe)."""
    config_path = get_client_config_path()
    if not config_path.exists():
        return {}
    try:
        with config_path.open("r", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, json.JSONDecodeError):
        return {}


def get_active_plugins() -> list[str]:
    """Return dotted Django app paths for every active plugin declared in client-config.json."""
    config = get_client_config()
    plugins = config.get("active_plugins", [])

    django_apps: list[str] = []
    for name in plugins:
        plugin_backend = BASE_DIR / "plugins" / name / "backend"
        if plugin_backend.exists():
            django_apps.append(f"plugins.{name}.backend")
    return django_apps


def get_plugin_urls() -> list[tuple[str, str]]:
    """Discover URL modules exposed by active plugins following PLUGIN_SPEC."""
    urls: list[tuple[str, str]] = []
    for app_path in get_active_plugins():
        plugin_name = app_path.split(".")[1]
        url_file = BASE_DIR / "plugins" / plugin_name / "backend" / "urls.py"
        if url_file.exists():
            urls.append(("api/", f"{app_path}.urls"))
    return urls


def get_plugin_config(plugin_name: str, default: dict[str, Any] | None = None) -> dict[str, Any]:
    """Read isolated runtime parameters for a specific plugin or core module."""
    config = get_client_config()
    plugin_configs = config.get("plugin_config", {})
    return plugin_configs.get(plugin_name, default if default is not None else {})
