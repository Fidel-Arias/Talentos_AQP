# Talentos AQP — Plan y arquitectura

Sistema web para la academia de vóley Talentos AQP (Arequipa, Perú): registro, inicio de sesión, horarios e inscripciones, y pagos con Yape.

> Estado: Entrega 1 en desarrollo y sitio desplegado en `talentosaqp.pe` (2026-12-15). Este documento fija la base técnica; el detalle vigente está en [`docs/inscripciones/`](inscripciones/README.md) y el backlog en Jira (VG).

## 1. Stack

| Capa | Tecnología | Por qué |
|---|---|---|
| Backend | Python 3.12 + **FastAPI** | Tipado con Pydantic, async, OpenAPI automático, experiencia del equipo |
| ORM / migraciones | SQLAlchemy 2.x + Alembic | Estándar maduro, migraciones versionadas |
| Base de datos | **PostgreSQL 16** | Transacciones fuertes (pagos), JSONB para payloads de webhooks |
| Frontend | **React** + Vite + TypeScript | Experiencia del equipo, build rápido |
| UI de datos | TanStack Query + React Router | Cache de peticiones y rutas protegidas |
| Pagos | **Yape directo con QR** (C-17). En reserva, apagado: **Mercado Pago**: **Checkout Pro** en la Entrega 1 (Checkout Bricks en la versión 2, VG-15) + SDK `mercadopago` para Python | Único proveedor. Acepta Visa, Mastercard, etc. y Yape |
| Auth | OAuth 2.0 / OpenID Connect con **Google** + correo y contraseña (Argon2) | Requisito del cliente |
| Infra local | Docker Compose (api, web, db) | Entorno igual para todo el equipo |
| CI | GitHub Actions (lint + tests en cada PR) | Calidad antes de merge |
| Calidad | Ruff + mypy + pytest (backend); ESLint + Prettier + Vitest (frontend) | |

## 2. Arquitectura

**Monolito modular** con capas limpias. Un solo despliegue de API, dividido por módulos de negocio que no se acceden por dentro entre sí, solo mediante sus servicios.

```
backend/app/
  core/          config, seguridad (JWT, hashing), dependencias, errores
  db/            sesión SQLAlchemy, base de modelos
  modules/
    auth/        router, schemas, service, repository, models (usuarios, sesiones)
    alumnos/
    horarios/    categorías, horarios, inscripciones
    pagos/       servicio Mercado Pago, webhooks, historial
  main.py
frontend/src/
  api/  features/{auth,alumnos,horarios,pagos}/  components/  routes/
```

Patrones:
- **Router → Service → Repository** en cada módulo (el router no toca la BD).
- **Dependency Injection** de FastAPI para sesión de BD, usuario actual y roles.
- **Unit of Work** (una transacción por request) en operaciones de pago.
- **Idempotencia** en webhooks y en creación de pagos (`X-Idempotency-Key`).

```mermaid
flowchart LR
  U[Navegador React] -->|HTTPS + JWT| API[FastAPI]
  U -->|iframe seguro / token| MP[(Mercado Pago)]
  U -->|OAuth 2.0| G[Google]
  API --> DB[(PostgreSQL)]
  API -->|SDK| MP
  MP -->|Webhook firmado| API
```

## 3. Seguridad y autenticación

- **Dos métodos de login**, una sola cuenta: Google (OAuth 2.0 Authorization Code + PKCE, se valida el `id_token`) y correo + contraseña (Argon2id). Una cuenta puede tener ambos vinculados por email verificado.
- **Access token**: JWT corto (≈15 min), se valida sin ir a la BD.
- **Refresh token**: opaco, en cookie `httpOnly; Secure; SameSite=Strict`, guardado **hasheado** en la tabla `sesiones` (dispositivo, IP, expiración). Rotación en cada uso y detección de reuso (si se reutiliza uno viejo, se revoca toda la familia).
- Solo el refresh consulta la BD → el login no se repite y no hay carga excesiva.
- Cierre de sesión individual o de todos los dispositivos (revocar filas de `sesiones`).
- **Roles**: `admin`, `entrenador`, `apoderado` (y `alumno` si aplica). Autorización por dependencia `require_role(...)`.
- Rate limiting en login y refresh, CORS restringido, cabeceras de seguridad, validación Pydantic, secretos solo por variables de entorno.

## 4. Pagos

> **Cambio del 15-dic-2026 (C-17):** por la comisión, el cliente decidió cobrar **solo con Yape directo**: código QR o número, **captura subida a la plataforma** y registro manual en el panel (RF-11). Lo que sigue describe la integración con Mercado Pago, que está construida pero **apagada** (sin credenciales en producción) por si se reactiva. Ver [`inscripciones/cambios/C-17-pago-solo-yape.md`](inscripciones/cambios/C-17-pago-solo-yape.md).

> **Entrega 1 (decisión del equipo, 14-dic):** se usa **Checkout Pro**. El backend crea una preferencia con el monto del servidor y `external_reference` = id de la inscripción; el apoderado paga en la página de Mercado Pago (Yape o tarjeta) y vuelve por las `back_urls`. El pago se confirma por webhook. También se registra el pago manual (Yape directo o transferencia). Lo que sigue describe la **versión 2** con Bricks (VG-15).

- El formulario de tarjeta es el **Card Payment Brick**: los campos viven en un iframe de Mercado Pago, el navegador recibe un **token** y el backend cobra con ese token. El servidor **nunca** ve ni guarda el número de tarjeta (PCI SAQ-A).
- **Tarjetas guardadas**: cada apoderado se crea como *Customer* en Mercado Pago (`usuarios.mp_customer_id`). El Brick muestra sus tarjetas y solo pide CVV.
- **Yape** también disponible desde el Brick / Payment Brick.
- **Webhooks**: se valida la firma `x-signature`, se registra el evento en `webhook_eventos` (id único) y se consulta el pago a la API antes de cambiar el estado. Procesamiento idempotente.
- Estados internos: `pendiente → aprobado | rechazado | reembolsado`.
- Desarrollo siempre con credenciales y usuarios de **prueba** de Mercado Pago.

Docs: https://www.mercadopago.com/developers/en/docs/checkout-bricks/payment-brick/introduction · https://www.mercadopago.com.ar/developers/es/docs/checkout-bricks/payment-brick/advanced-features/customers-cards

## 5. Modelo de datos preliminar

> **Módulos reales:** en la Entrega 1, alumnos, horarios, inscripciones y pagos viven juntos en `modules/inscripciones/`, no en los módulos separados de la sección 2.
>
> **Modelo vigente:** [`docs/inscripciones/03-diseno-datos.md`](inscripciones/03-diseno-datos.md) (v0.2), implementado en VG-5. La tabla de abajo es el esbozo inicial.

| Tabla | Campos clave |
|---|---|
| usuarios | id, email (único), nombre, password_hash (null si solo Google), google_sub (único, null), rol, email_verificado, mp_customer_id, activo |
| sesiones | id, usuario_id, refresh_token_hash, familia_id, user_agent, ip, expira_en, revocada_en |
| alumnos | id, apoderado_id → usuarios, nombres, apellidos, fecha_nacimiento, dni, categoria_id |
| categorias | id, nombre (ej. Sub-12), edad_min, edad_max |
| horarios | id, categoria_id, entrenador_id → usuarios, dia_semana, hora_inicio, hora_fin, sede/cancha, cupo |
| inscripciones | id, alumno_id, horario_id, estado, fecha_inicio |
| planes | id, nombre, monto, moneda (PEN), periodicidad |
| pagos | id, usuario_id, inscripcion_id, plan_id, monto, estado, metodo, mp_payment_id (único), idempotency_key, creado_en |
| webhook_eventos | id, mp_event_id (único), tipo, payload JSONB, recibido_en, procesado_en |

## 6. Ramas y despliegue (Git Flow simplificado)

- `main` → **producción**. Protegida: solo merge por PR aprobado y CI verde.
- `develop` → integración / entorno **dev** o staging.
- `feature/<req>` → una rama por requerimiento, sale de `develop` y vuelve a `develop` por PR. Ej.: `feature/auth-google`, `feature/auth-correo`, `feature/horarios`, `feature/pagos-mercadopago`.
- `hotfix/<desc>` → sale de `main`, vuelve a `main` y `develop`.
- `release/x.y.z` (opcional) para congelar una versión antes de pasar a `main`.
- Commits con Conventional Commits (`feat:`, `fix:`, `docs:`...).

## 7. Plan por fases

> El avance real por historia está en la [Unidad 7](inscripciones/07-seguimiento-control.md). Al 15-dic están hechas la base, el acceso con correo, la oferta y la inscripción; el pago está en `develop`. El login con Google pasó a VG-29.

1. **Base (avance 14-dic):** este documento + esqueleto del repo (`backend/`, `frontend/`, `docker-compose.yml`, `.env.example`, CI). Rama `develop` creada.
2. **Autenticación:** registro/login con correo, login con Google, refresh con sesiones en BD, roles, pantallas de login/registro.
3. **Horarios:** CRUD de categorías y horarios (admin), inscripción de alumnos con control de cupo, vista de horarios para apoderados.
4. **Pagos:** Entrega 1 con Checkout Pro (Yape y tarjeta), webhook y pago manual; versión 2 con Card Payment Brick, tarjetas guardadas y suscripciones (VG-15).

## 8. Pendiente con la academia

- Requisitos formales (roles exactos, sedes, categorías, montos y periodicidad de cuotas).
- Cuenta de Mercado Pago del negocio y credenciales de producción.
- Si quieren además "transferencia" manual con comprobante validado por admin.
- ~~Hosting de producción y dominio~~: resuelto, VPS de InterServer y `talentosaqp.pe` ([despliegue](despliegue.md)).
