# Developed by FireSeed - Fueling Innovation
from django.test import TestCase
from rest_framework.test import APIClient

from backend_core.hooks import HookRegistry
from backend_core.plugin_loader import get_active_plugins, get_plugin_config, get_plugin_urls


class MicrokernelArchitectureTests(TestCase):
    def test_plugin_loader_discovers_active_plugins_from_config(self):
        active = get_active_plugins()
        self.assertIn("plugins.auth.backend", active)
        self.assertIn("plugins.audit_hooks.backend", active)

    def test_plugin_loader_discovers_plugin_urls(self):
        urls = dict(get_plugin_urls())
        self.assertIn("api/", urls)

    def test_plugin_config_returns_isolated_section_or_default(self):
        core_cfg = get_plugin_config("core")
        self.assertEqual(core_cfg.get("hours_cancellation_limit"), 25)
        self.assertEqual(get_plugin_config("non_existent_plugin", {"enabled": False}), {"enabled": False})

    def test_hook_registry_execute_pipeline_order(self):
        bus = HookRegistry()
        bus.register("pipeline", lambda d: {**d, "steps": d["steps"] + ["first"]})
        bus.register("pipeline", lambda d: {**d, "steps": d["steps"] + ["second"]})

        result = bus.execute("pipeline", {"steps": []})
        self.assertEqual(result["steps"], ["first", "second"])

    def test_hook_registry_emit_is_fail_safe(self):
        bus = HookRegistry()
        received: list[str] = []

        def broken_listener(_payload):
            raise RuntimeError("Simulated third-party plugin crash")

        def healthy_listener(payload):
            received.append(payload["event"])

        bus.register("after_action", broken_listener)
        bus.register("after_action", healthy_listener)

        # Must NOT raise even though broken_listener crashes
        bus.emit("after_action", {"event": "ok"})
        self.assertEqual(received, ["ok"])

    def test_health_endpoint_exposes_active_plugins(self):
        client = APIClient()
        response = client.get("/api/health/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "ok")
        self.assertIn("auth", response.data["active_plugins"])
        self.assertIn("audit_hooks", response.data["active_plugins"])
