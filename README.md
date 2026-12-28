<div align="center">

# FireSeed Booking Core

### Motor Backend Modular SaaS de Reservas — Arquitectura Microkernel + Config-Driven + Concurrencia ACID

[![Python](https://img.shields.io/badge/Python-3.12-241142?style=flat&labelColor=14071E)](https://www.python.org/)&nbsp;
[![Django](https://img.shields.io/badge/Django-4.2%20%2B%20DRF-241142?style=flat&labelColor=14071E)](https://www.django-rest-framework.org/)&nbsp;
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15%20ACID-241142?style=flat&labelColor=14071E)](https://www.postgresql.org/)&nbsp;
[![Architecture](https://img.shields.io/badge/Pattern-Microkernel-DAAF6C?style=flat&labelColor=14071E)](#arquitectura-microkernel)

</div>

---

## Resumen Ejecutivo

**FireSeed Booking Core** es el núcleo backend sobre el cual corren plataformas verticales de reservas en producción (como [Violett Pilates](https://violett.com.ar/pilates)). Fue diseñado con arquitectura **Microkernel (Plug-in Architecture)** y **Config-Driven** para resolver un problema concreto: *cómo operar múltiples rubros o clientes sobre una misma base sólida de reservas ACID, autenticación JWT y RBAC sin duplicar código ni convertir el repositorio en un monolito imposible de mantener.*

> **Qué demuestra este repositorio:**
> - **Arquitectura Microkernel real:** carga dinámica de apps, rutas y parámetros desde `config/client-config.json` + bus de eventos desacoplado (`HookRegistry`).
> - **Integridad Transaccional ACID:** `@transaction.atomic`, bloqueo pesimista a nivel de fila (`select_for_update()`), `CheckConstraint` y `UniqueConstraint` parcial en base de datos para tolerancia cero al *double-booking*.
> - **Seguridad Backend práctica:** autenticación JWT, RBAC (`ADMIN`, `INSTRUCTOR`, `CLIENT`), protección anti-IDOR a nivel de dominio y rate limiting (throttling) por alcance.
> - **Listo para producción y CI:** Docker Compose con PostgreSQL 15, healthcheck `/api/health/`, GitHub Actions CI y suite de tests automatizados.

---

## Arquitectura Microkernel

```mermaid
flowchart TD
    CFG["config/client-config.json\n(active_plugins + reglas por vertical)"]

    subgraph KERNEL["FIRESEED BOOKING CORE (Núcleo Agnóstico)"]
        LOADER["plugin_loader.py\nAutodescubrimiento de Apps, URLs y Config"]
        BUS["hooks.py (HookRegistry)\nBus Pub/Sub Fail-Safe"]
        AUTH_RBAC["JWT Auth + RBAC + Anti-IDOR\nThrottling & No-Cache Middleware"]
        ACID["BookingService (ACID)\n@transaction.atomic + select_for_update()"]
    end

    subgraph PLUGINS["PLUGINS DESACOPLADOS ('Legos' bajo PLUGIN_SPEC)"]
        P1["plugins/auth/\nRegistro, JWT, Perfil (/api/auth/*)"]
        P2["plugins/audit_hooks/\nAuditoría vía HookRegistry (/api/audit/*)"]
        P3["plugins/<nuevo_plugin>/\nWaitlist, Pagos, WhatsApp, IA..."]
    end

    DB[("PostgreSQL 15\nCheckConstraints + UniqueConstraints + Row Locks")]

    CFG --> LOADER
    LOADER --> P1
    LOADER --> P2
    LOADER -.-> P3
    AUTH_RBAC --> ACID
    ACID --> DB
    ACID -->|transaction.on_commit| BUS
    BUS -->|emit / execute| P2
    BUS -.-> P3
```

### ¿Por qué Microkernel y no Monolito Clásico ni Microservicios?

| Alternativa | Problema que evita FireSeed Core |
| :--- | :--- |
| **Monolito acoplado** | Cada cliente nuevo obliga a hacer un fork o llenar el código de `if client == "pilates":`. Un cambio en pagos rompe agenda. |
| **Microservicios prematuros** | Agrega latencia de red, transacciones distribuidas complejas (Sagas) y sobrecosto DevOps innecesario para un motor de reservas transaccional. |
| **Microkernel (Elegido)** | Mantiene **transacciones ACID locales en PostgreSQL** y despliegue simple en un solo contenedor API, pero aísla cada funcionalidad de negocio en plugins enchufables que se encienden o apagan por configuración. |

---

## Garantías de Concurrencia ACID y Seguridad

1. **Cero *double-booking* en horarios pico (`core/services.py`):**
   - `BookingService.create_booking()` bloquea las filas de `Usuario` y `SessionSlot` en orden determinista mediante `select_for_update()` dentro de `@transaction.atomic`.
   - Dos requests simultáneos por el último cupo se serializan a nivel de fila en PostgreSQL: el primero confirma y descuenta el crédito con expresiones atómicas `F()`; el segundo recibe `409 Conflict`.
2. **Invariantes reforzados en Base de Datos (`core/models.py`):**
   - `CheckConstraint(booked_count <= max_capacity)` impide sobreventas incluso fuera del ORM.
   - `UniqueConstraint(fields=["user", "slot"], condition=Q(status="CONFIRMED"))` prohíbe dos reservas activas del mismo usuario en el mismo turno.
3. **Regla configurable de cancelación en UTC:**
   - Todo timestamp vive en UTC. Si el usuario cancela antes de la ventana configurada (`hours_cancellation_limit`, por defecto `25h`), libera el cupo y recupera su crédito (`CANCELLED_REFUND`); si cancela dentro de la ventana, libera el cupo para lista de espera pero consume el crédito (`CANCELLED_LATE`).
4. **Protección Anti-IDOR y RBAC:**
   - Ningún cliente puede cancelar ni listar reservas de otro usuario (`403 Forbidden` validado en la capa de dominio y permisos).

---

## Estructura del Proyecto

```text
fireseed-booking-core/
├── backend_core/
│   ├── plugin_loader.py         # Cargador dinámico de plugins y URLs desde JSON
│   ├── hooks.py                 # Bus de eventos Pub/Sub (HookRegistry)
│   ├── settings.py              # Config Django + DRF + JWT + PostgreSQL/SQLite
│   └── urls.py                  # Core API + inyección dinámica de rutas de plugins
├── core/
│   ├── models.py                # Usuario (email-first), SessionSlot y Booking (constraints DB)
│   ├── services.py              # BookingService ACID + disparo de hooks on_commit
│   ├── permissions.py           # IsAdminRole e IsOwnerOrAdmin (Anti-IDOR)
│   ├── views.py / serializers.py / urls.py
│   └── tests/
│       ├── test_microkernel.py  # Tests del loader, hooks fail-safe y /api/health/
│       └── test_booking_acid.py # Tests de concurrencia, regla 25h, JWT y anti-IDOR
├── plugins/
│   ├── auth/backend/            # Plugin de registro, JWT y perfil (/api/auth/*)
│   └── audit_hooks/backend/     # Plugin reactivo desacoplado vía HookRegistry
├── config/
│   ├── client-config.json                # Configuración activa (Estudio Demo)
│   └── client-config.clinic.example.json # Ejemplo multi-vertical (Clínica)
├── PLUGIN_SPEC.md               # Contrato técnico para crear nuevos plugins
├── Dockerfile & docker-compose.yml
└── .github/workflows/ci.yml     # CI automático (Django check + migrations + tests)
```

---

## Quickstart (Levantar el Proyecto en 1 Minuto)

### Opción A — Con Docker Compose (PostgreSQL 15 + Django + Gunicorn)
```bash
git clone https://github.com/Alex7i7o/fireseed-booking-core.git
cd fireseed-booking-core
docker compose up --build
```
Verificá que el motor y sus plugins estén activos en:
`GET http://localhost:8000/api/health/`

### Opción B — En Local (Python 3.12, sin Docker, con fallback automático a SQLite)
```bash
python -m venv venv
# Windows PowerShell:
.\venv\Scripts\Activate.ps1
# Linux / macOS:
# source venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py runserver
```

### Correr la Suite de Tests
```bash
python manage.py test --verbosity=2
```

---

## Cómo Duplicar el Motor para un Nuevo Cliente o Vertical

**No hace falta clonar ni modificar código del Core.** Cada instancia/vertical se configura mediante un archivo JSON independiente apuntado por la variable de entorno `CLIENT_CONFIG_PATH`:

1. Creá un nuevo archivo en `config/` (ver ejemplo real en [`config/client-config.clinic.example.json`](config/client-config.clinic.example.json)):
   ```json
   {
     "client_id": "clinica_norte",
     "business_name": "Clínica Norte",
     "active_plugins": ["auth"],
     "plugin_config": {
       "core": {
         "default_max_capacity": 1,
         "hours_cancellation_limit": 24
       }
     }
   }
   ```
2. Levantá el contenedor o entorno apuntando a esa configuración y a su propia base de datos PostgreSQL aislada:
   ```bash
   CLIENT_CONFIG_PATH=/app/config/client-config.clinic.example.json
   DATABASE_URL=postgres://clinica_user:pass@db_clinica:5432/clinica_db
   ```
3. Al arrancar, `plugin_loader.py` activa únicamente los plugins declarados y aplica las reglas de negocio del nuevo vertical sin tocar `core/`.

---

## Cómo Crear y Enchufar un Nuevo Plugin Paso a Paso

Para agregar una nueva capacidad (por ejemplo, `plugins/waitlist/` que avisa cuando se libera un cupo) siguiendo [`PLUGIN_SPEC.md`](PLUGIN_SPEC.md):

1. **Creá la carpeta del plugin:**
   ```text
   plugins/waitlist/
   ├── __init__.py
   └── backend/
       ├── __init__.py
       ├── apps.py
       └── hooks.py
   ```
2. **Suscribite al evento del Core en `hooks.py` (sin importar lógica interna de otros plugins):**
   ```python
   # plugins/waitlist/backend/hooks.py
   def notify_waitlist_on_cancel(payload: dict) -> None:
       slot_id = payload["slot_id"]
       # Notificar al primer usuario en lista de espera del slot_id
       print(f"[Waitlist] Cupo liberado en slot #{slot_id}")
   ```
3. **Registralo al iniciar Django en `apps.py`:**
   ```python
   # plugins/waitlist/backend/apps.py
   from django.apps import AppConfig

   class WaitlistPluginConfig(AppConfig):
       default_auto_field = "django.db.models.BigAutoField"
       name = "plugins.waitlist.backend"
       label = "plugin_waitlist"

       def ready(self) -> None:
           from backend_core.hooks import registry
           from plugins.waitlist.backend.hooks import notify_waitlist_on_cancel

           registry.register("after_booking_cancel", notify_waitlist_on_cancel)
   ```
4. **Activalo en `config/client-config.json`:**
   ```json
   "active_plugins": ["auth", "audit_hooks", "waitlist"]
   ```
   Si mañana lo sacás de `active_plugins`, desaparece limpiamente sin romper ningún endpoint del Core.

---

## Endpoints Principales de la API

| Método | Ruta | Origen | Auth / Rol | Descripción |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/health/` | `core` | Público | Estado del servicio y manifiesto de plugins activos. |
| `POST` | `/api/auth/register/` | `plugins.auth` | Público | Alta de nuevo usuario (email-first, rol `CLIENT`). |
| `POST` | `/api/auth/token/` | `plugins.auth` | Público | Emisión de par JWT (`access` + `refresh`). |
| `GET` | `/api/auth/me/` | `plugins.auth` | JWT | Datos y créditos del usuario autenticado. |
| `GET` | `/api/slots/` | `core` | JWT | Lista de turnos futuros disponibles con `spots_available`. |
| `POST` | `/api/slots/` | `core` | JWT + `ADMIN` | Creación de un nuevo turno con capacidad máxima. |
| `GET` | `/api/bookings/` | `core` | JWT | Lista de reservas propias (o todas si es `ADMIN`). |
| `POST` | `/api/bookings/` | `core` | JWT | Reserva atómica ACID (`select_for_update` + descuento de crédito). |
| `POST` | `/api/bookings/<id>/cancel/` | `core` | JWT (Owner/Admin) | Cancelación con evaluación automática de ventana UTC (25h). |
| `GET` | `/api/audit/events/` | `plugins.audit_hooks` | JWT + `ADMIN` | Bitácora de eventos capturados vía `HookRegistry`. |

---

## Autor

**Alex Agüero** — Full Stack & Applied AI Developer  
[alex.fireseed.tech](https://alex.fireseed.tech) · [LinkedIn](https://www.linkedin.com/in/alex7i7o/) · [fireseed-ui en npm](https://www.npmjs.com/package/fireseed-ui)
