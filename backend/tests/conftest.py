"""Fixtures de pruebas.

Las pruebas corren contra PostgreSQL real (diseño §10), en una base aparte
``<nombre>_test`` para no tocar los datos de desarrollo. Se crea si no existe y
se migra con Alembic al iniciar la sesión de pytest.
"""

import os
from collections.abc import Iterator
from datetime import date
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

# Debe ir antes de importar la app: el engine se crea al importar app.db.session.
_url = make_url(
    os.environ.get("DATABASE_URL", "postgresql+psycopg://talentos:talentos@localhost:5432/talentos")
)
if not (_url.database or "").endswith("_test"):
    _url = _url.set(database=f"{_url.database}_test")
os.environ["DATABASE_URL"] = _url.render_as_string(hide_password=False)

import pytest  # noqa: E402
from alembic.config import Config  # noqa: E402
from ayudas import usuario  # noqa: E402
from ayudas_pagos import SECRETO, PasarelaFalsa, instalar  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from alembic import command  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.main import create_app  # noqa: E402
from app.modules.auth.limitador import limitador_login  # noqa: E402
from app.modules.inscripciones.models import Periodo  # noqa: E402
from app.modules.inscripciones.pago_service import (  # noqa: E402
    limitador_pagos,
    limitador_verificacion,
)

_BACKEND = Path(__file__).resolve().parent.parent


def _crear_base_si_no_existe() -> None:
    admin = create_engine(_url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        existe = conn.scalar(
            text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": _url.database}
        )
        if not existe:
            conn.execute(text(f'CREATE DATABASE "{_url.database}"'))
    admin.dispose()


@pytest.fixture(scope="session", autouse=True)
def _base_de_datos() -> None:
    _crear_base_si_no_existe()
    config = Config(str(_BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(_BACKEND / "alembic"))
    command.upgrade(config, "head")


# Tablas con datos de cada prueba. El catálogo inicial (migración de datos) se conserva.
# No se usa TRUNCATE ... CASCADE sobre usuarios: arrastraría a horarios (entrenador_id).
_TABLAS_DE_PRUEBA = (
    "capturas_pago, pagos, webhook_eventos, inscripciones, consentimientos, alumnos, periodos,"
    " sesiones"
)


@pytest.fixture(autouse=True)
def _limpiar() -> Iterator[None]:
    yield
    limitador_login.reiniciar()
    limitador_pagos.reiniciar()
    limitador_verificacion.reiniciar()
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {_TABLAS_DE_PRUEBA} RESTART IDENTITY"))
        conn.execute(text("UPDATE horarios SET entrenador_id = NULL"))
        conn.execute(text("DELETE FROM usuarios"))


@pytest.fixture
def db() -> Iterator[Session]:
    """Sesión dentro de una transacción que se deshace al final de la prueba.

    Para probar una restricción que debe fallar: ``with pytest.raises(IntegrityError),
    db.begin_nested(): ...``; el savepoint deja la sesión usable después.
    """
    with engine.connect() as conn:
        transaccion = conn.begin()
        sesion = Session(bind=conn, join_transaction_mode="create_savepoint")
        try:
            yield sesion
        finally:
            sesion.close()
            transaccion.rollback()


@pytest.fixture
def client() -> TestClient:
    # https: la cookie del refresh es Secure y el cliente no la reenvía por http.
    return TestClient(create_app(), base_url="https://testserver")


# --- Inscripciones (VG-8 y VG-11) ---------------------------------------------------------


@pytest.fixture
def periodo() -> int:
    with SessionLocal() as db:
        nuevo = Periodo(
            nombre="2027",
            fecha_inicio_clases=date(2027, 3, 1),
            fecha_fin=date(2027, 12, 20),
            fecha_corte_edad=date(2027, 3, 1),
            minutos_reserva=30,
            inscripciones_abiertas=True,
        )
        db.add(nuevo)
        db.commit()
        return nuevo.id


@pytest.fixture
def apoderado() -> tuple[int, dict[str, str]]:
    return usuario()


# --- Pagos (VG-9) -------------------------------------------------------------------------


@pytest.fixture
def pasarela(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> PasarelaFalsa:
    """Mercado Pago falso inyectado en la app del ``client``, con el pago en línea configurado."""
    monkeypatch.setattr(get_settings(), "mp_access_token", "token-de-prueba")
    monkeypatch.setattr(get_settings(), "mp_webhook_secret", SECRETO)
    falsa = PasarelaFalsa()
    instalar(client.app, falsa)
    return falsa


@pytest.fixture
def secreto_webhook(monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.setattr(get_settings(), "mp_webhook_secret", SECRETO)
    return SECRETO
