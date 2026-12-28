# PLUGIN_SPEC — Contrato Oficial de Plugins Backend (`fireseed-booking-core`)

Este documento define las reglas obligatorias que debe cumplir cualquier plugin ("Lego") para enchufarse o desenchufarse del núcleo Microkernel sin romper el resto de la aplicación.

---

## 1. Estructura Obligatoria de Directorios

Todo plugin vive bajo `plugins/<nombre_plugin>/backend/`:

```text
plugins/<nombre_plugin>/
├── __init__.py
└── backend/
    ├── __init__.py
    ├── apps.py          # Obligatorio: AppConfig con label único (ej. plugin_<nombre>)
    ├── models.py        # Opcional: tablas propias del plugin
    ├── serializers.py   # Opcional: serializadores DRF
    ├── views.py         # Opcional: endpoints REST propios
    ├── urls.py          # Opcional: inyectado automáticamente bajo /api/
    └── hooks.py         # Opcional: listeners registrados en backend_core.hooks.registry
```

---

## 2. Descubrimiento Automático y Activación

El núcleo **nunca** importa un plugin de forma estática. El archivo `config/client-config.json` gobierna qué módulos se cargan al iniciar Django:

```json
{
  "active_plugins": ["auth", "audit_hooks", "waitlist"],
  "plugin_config": {
    "waitlist": {
      "auto_notify": true
    }
  }
}
```

- `backend_core.plugin_loader.get_active_plugins()` registra `plugins.<nombre>.backend` en `INSTALLED_APPS`.
- `backend_core.plugin_loader.get_plugin_urls()` monta automáticamente `plugins.<nombre>.backend.urls` bajo `/api/`.
- `backend_core.plugin_loader.get_plugin_config("<nombre>")` lee la configuración aislada del plugin.

---

## 3. Reglas de Aislamiento (Independencia Total)

1. **Cero lógica de negocio específica en el Core:** `core/` y `backend_core/` solo proveen primitivas universales (usuarios, roles RBAC, reservas ACID, bus de eventos y cargador de configuración).
2. **Prohibido importar entre plugins:** un plugin `A` jamás debe hacer `from plugins.B...`. Toda comunicación ocurre mediante `backend_core.hooks.registry`.
3. **Fail-Safe por diseño:**
   - Si quitás un plugin de `active_plugins`, el resto de la API debe seguir operando al 100%.
   - Los eventos emitidos con `registry.emit(...)` están aislados con manejo de excepciones para que un fallo en un plugin secundario (ej. auditoría o notificaciones) nunca haga fallar una reserva confirmada en el Core.

---

## 4. Hooks Oficiales Disponibles en el Core

| Hook | Tipo | Cuándo se dispara | Payload / Contexto |
| :--- | :--- | :--- | :--- |
| `before_booking_create` | `execute` (pipeline) | Dentro de la transacción, antes de crear la reserva. Permite bloquear devolviendo `{"blocked": True, "reason": "..."}`. | `{"user_id", "slot_id"}` |
| `after_booking_create` | `emit` (on_commit) | Al confirmarse la transacción en base de datos. | `{"booking_id", "user_id", "user_email", "slot_id", "slot_title", "starts_at"}` |
| `after_booking_cancel` | `emit` (on_commit) | Al confirmarse una cancelación en base de datos. | `{"booking_id", "user_id", "slot_id", "refunded", "status"}` |
