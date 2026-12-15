"""Sesión de base de datos: una transacción por request (Unit of Work)."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

# READ COMMITTED explícito: el conteo de cupos que sigue a un SELECT ... FOR UPDATE
# debe ver las inscripciones ya confirmadas por otras transacciones (diseño de datos §4.4).
# En REPEATABLE READ no las vería y habría sobrecupo silencioso.
engine = create_engine(
    get_settings().database_url, pool_pre_ping=True, isolation_level="READ COMMITTED"
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """Abre la sesión, hace commit si el endpoint termina bien y rollback si falla."""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


# Usar siempre este alias en los routers: `def crear(..., db: DbSession)`.
# scope="function" hace que el commit ocurra ANTES de enviar la respuesta. Con el
# scope por defecto, el commit corre después y un error al confirmar (p. ej. una
# restricción UNIQUE de cupo o de pago) dejaría al cliente con un 201 falso.
DbSession = Annotated[Session, Depends(get_db, scope="function")]
