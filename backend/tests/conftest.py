"""Fixtures de pruebas.

Las pruebas corren contra PostgreSQL real (diseño §10), en una base aparte
``<nombre>_test`` para no tocar los datos de desarrollo. Se crea si no existe y
se migra con Alembic al iniciar la sesión de pytest.
"""

import os
from collections.abc import Iterator
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

# Debe ir antes de importar la app: el engine se crea al importar app.db.session.
_url = make_url(
    os.environ.get("DATABASE_URL", "postgresql+psycopg://talentos:talentos@localhost:5432/talentos")
)
if not (_url.database or "").endswith("_test"):
    _url = _url.set(database=f"{_url.database}_test")
os.environ["DATABASE_URL"] = _url.render_as_string(hide_password=False)

import pytest  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from alembic import command  # noqa: E402
from app.db.session import engine  # noqa: E402
from app.main import create_app  # noqa: E402
from app.modules.auth.limitador import limitador_login  # noqa: E402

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


@pytest.fixture(autouse=True)
def _limpiar() -> Iterator[None]:
    yield
    limitador_login.reiniciar()
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE usuarios, sesiones RESTART IDENTITY CASCADE"))


@pytest.fixture
def client() -> TestClient:
    # https: la cookie del refresh es Secure y el cliente no la reenvía por http.
    return TestClient(create_app(), base_url="https://testserver")
