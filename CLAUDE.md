# CLAUDE.md — Talentos AQP

Sistema web para una academia de vóley (Arequipa, Perú). Trabajo real para un cliente. Idioma del equipo: español (código y nombres de tablas en español cuando sea dominio del negocio).

**Lee `docs/PLAN.md` antes de empezar**: ahí están el stack, la arquitectura, el modelo de datos, la seguridad, los pagos y la estrategia de ramas. El flujo de ramas, commits y PR está en `CONTRIBUTING.md`.

## Resumen de decisiones (no cambiar sin consultar)

- Backend: FastAPI + SQLAlchemy 2 + Alembic + PostgreSQL. Frontend: React + Vite + TypeScript.
- Monolito modular: `backend/app/modules/{auth,alumnos,horarios,pagos}`, cada uno con router → service → repository.
- Auth: Google OAuth 2.0 (Authorization Code + PKCE) **y** correo + contraseña (Argon2id). Access JWT corto; refresh token opaco en cookie httpOnly, guardado hasheado en tabla `sesiones`, con rotación.
- Pagos: **solo Yape al número de la academia, con captura** (cambio C-17, `docs/inscripciones/cambios/C-17-pago-solo-yape.md`). El apoderado sube la captura, la inscripción queda en `pago_por_revisar` con el cupo guardado y el admin la aprueba (número de operación) o la rechaza con motivo. Mercado Pago se retira (VG-33); sus tablas y pagos históricos se conservan. Capturas: solo JPEG/PNG/WebP ≤ 5 MB validados por contenido, sin metadatos, visibles solo para el dueño y los admins; nunca loguear su contenido.
- Plazo: la Entrega 1 se entrega el **15-dic-2026**. Backlog y responsables en Jira (proyecto VG).
- Moneda: PEN. Zona horaria: America/Lima.

## Reglas de trabajo

- Ramas: `main` (producción), `develop` (dev), `feature/<requerimiento>` desde `develop`, `hotfix/<desc>` desde `main`. Nunca commitear directo a `main` ni a `develop`; todo por PR.
- Conventional Commits.
- Secretos solo en `.env` (nunca en el repo). Mantener `.env.example` actualizado.
- Cada endpoint nuevo con tests (pytest). Cada migración con Alembic, nunca editar una migración ya mergeada.

## Comandos

- `docker compose up --build` — levanta api (:8000), web (:5173) y db (:5432).
- Backend (en `backend/`): `ruff check .`, `ruff format .`, `mypy app`, `pytest`, `alembic upgrade head`.
- Dependencias del backend: versiones fijadas en `backend/requirements.lock`. Al cambiar `pyproject.toml`, regenerarlo con `uv pip compile` (ver README) y commitear ambos.
- Frontend (en `frontend/`): `npm run lint`, `npm run format`, `npm test`, `npm run build`, `npm run dev`.
- Errores de negocio: lanzar subclases de `app.core.errors.ErrorDominio`; el manejador global responde `{"codigo", "mensaje"}`.
- Modelos nuevos: registrarlos en `backend/app/db/models.py`.
- Sesión de BD en los routers: usar siempre `db: DbSession` (`app.db.session`), que confirma la transacción antes de responder.
