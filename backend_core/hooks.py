# Developed by FireSeed - Fueling Innovation
from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

logger = logging.getLogger(__name__)


class HookRegistry:
    """
    Lightweight synchronous Pub/Sub event bus for Microkernel decoupling.

    Plugins subscribe to domain lifecycle hooks (e.g. `after_booking_create`,
    `after_booking_cancel`) without importing each other or coupling to Core.
    """

    def __init__(self) -> None:
        self._listeners: dict[str, list[Callable[..., Any]]] = {}

    def register(self, hook_name: str, func: Callable[..., Any]) -> None:
        """Register a listener for a named hook (idempotent)."""
        listeners = self._listeners.setdefault(hook_name, [])
        if func not in listeners:
            listeners.append(func)

    def unregister(self, hook_name: str, func: Callable[..., Any]) -> None:
        """Remove a listener from a named hook if present."""
        if hook_name in self._listeners and func in self._listeners[hook_name]:
            self._listeners[hook_name].remove(func)

    def clear(self, hook_name: str | None = None) -> None:
        """Clear listeners for a specific hook or all hooks (useful in tests)."""
        if hook_name is None:
            self._listeners.clear()
        else:
            self._listeners.pop(hook_name, None)

    def execute(self, hook_name: str, data: Any, **kwargs: Any) -> Any:
        """
        Pipeline hook: runs listeners in registration order, passing the returned
        `data` from each listener to the next.
        """
        for func in self._listeners.get(hook_name, []):
            data = func(data, **kwargs)
        return data

    def emit(self, hook_name: str, payload: dict[str, Any]) -> None:
        """
        Fail-safe notification hook: invokes listeners without allowing a faulty
        optional plugin to crash the Core transaction.
        """
        for func in self._listeners.get(hook_name, []):
            try:
                func(payload)
            except Exception:
                logger.exception("Hook listener failed for '%s': %s", hook_name, func)


registry = HookRegistry()
