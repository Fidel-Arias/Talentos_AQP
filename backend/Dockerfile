FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY . .
# Versiones fijadas en requirements.lock (ver README, "Dependencias").
RUN pip install --upgrade pip && pip install -c requirements.lock -e ".[dev]"

RUN useradd --create-home api && chown -R api /app
USER api

EXPOSE 8000
# Aplica las migraciones pendientes y levanta la API.
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
