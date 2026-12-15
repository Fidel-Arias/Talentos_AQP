# Talentos AQP

Sistema web para la academia de vóley Talentos AQP: registro e inicio de sesión (Google y correo), horarios e inscripciones, y pagos con Yape (código QR).

- Plan y arquitectura: [docs/PLAN.md](docs/PLAN.md)
- Guía para Claude Code: [CLAUDE.md](CLAUDE.md)
- Cómo contribuir (ramas, commits, PR): [CONTRIBUTING.md](CONTRIBUTING.md)

## Cómo levantar el proyecto

Requisitos: Docker y Docker Compose. Para trabajar fuera de Docker: Python 3.12 y Node 22.

```bash
cp .env.example .env
docker compose up --build
```

- Web: http://localhost:5173
- API: http://localhost:8000/api/v1/health · documentación en http://localhost:8000/api/docs
- PostgreSQL: `localhost:5432` (usuario, clave y base `talentos`)

### Sin Docker

```bash
# Backend (necesita PostgreSQL corriendo; puedes levantar solo la BD con: docker compose up db)
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -c requirements.lock -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --reload

# Frontend (en otra terminal)
cd frontend
npm install
npm run dev
```

### Migraciones

```bash
cd backend
alembic revision --autogenerate -m "descripcion corta"   # revisar el archivo generado antes de commitear
alembic upgrade head
```

Los modelos nuevos se registran en `backend/app/db/models.py` para que Alembic los detecte.

### Dependencias

Las versiones exactas del backend están en `backend/requirements.lock` (para Python 3.12, válido en Linux, Windows y macOS). Docker y la CI instalan con ese archivo. Para agregar o actualizar una dependencia:

```bash
cd backend
# 1. Editar pyproject.toml
# 2. Regenerar el lock (requiere uv: https://docs.astral.sh/uv/)
uv pip compile pyproject.toml --extra dev --universal --python-version 3.12 --no-header -o requirements.lock
# 3. Commitear pyproject.toml y requirements.lock juntos
```

El frontend ya fija sus versiones en `frontend/package-lock.json` (`npm ci`).

## Producción

Despliegue en el VPS con Docker Compose y HTTPS automático (Caddy + Let's Encrypt) para `talentosaqp.pe`: ver [docs/despliegue.md](docs/despliegue.md).

## Estructura

```
backend/
  app/
    core/        config (.env), errores de dominio con formato {codigo, mensaje}
    db/          Base de SQLAlchemy, sesión (una transacción por request), registro de modelos
    modules/     un módulo por carpeta: router → service → repository (+ schemas, models)
    main.py      crea la app, CORS, manejadores de error y monta /api/v1
  alembic/       migraciones
  tests/
frontend/
  src/
    api/         cliente HTTP (/api/v1) y ErrorApi
    components/  layout y componentes compartidos
    features/    pantallas por funcionalidad (inscripciones, admin, ...)
    routes/      rutas de React Router
```

## Ramas

- `main`: producción
- `develop`: desarrollo / integración
- `feature/<requerimiento>`: desde `develop`, vuelve por PR
- `hotfix/<desc>`: desde `main`
