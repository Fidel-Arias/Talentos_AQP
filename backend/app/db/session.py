"""Sesión de base de datos: una transacción por request (Unit of Work)."""

import functools
import inspect
from collections.abc import AsyncIterator, Callable
from typing import Annotated, Any

from fastapi import Depends
from fastapi.routing import APIRoute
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


async def get_db() -> AsyncIterator[Session]:
    """Abre la sesión, hace commit si el endpoint termina bien y rollback si falla.

    En los endpoints síncronos el commit y el cierre ya los hizo ``RutaTransaccional`` en el
    hilo del endpoint, y aquí no queda nada que enviar a la base. Es ``async`` para no pedir
    dos hilos más del threadpool (abrir y cerrar) en cada request.
    """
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


def _confirmar_en_el_hilo(endpoint: Callable[..., Any]) -> Callable[..., Any]:
    @functools.wraps(endpoint)  # FastAPI lee la firma del original (inspect.unwrap).
    def envoltura(*args: Any, **kwargs: Any) -> Any:
        sesiones = [valor for valor in kwargs.values() if isinstance(valor, Session)]
        try:
            resultado = endpoint(*args, **kwargs)
            for sesion in sesiones:
                sesion.commit()
            return resultado
        finally:
            for sesion in sesiones:
                sesion.close()  # Devuelve la conexión al pool (y hace rollback si falló).

    return envoltura


class RutaTransaccional(APIRoute):
    """Ruta que confirma y cierra la sesión en el mismo hilo del endpoint síncrono.

    FastAPI corre el endpoint síncrono en un hilo del threadpool (40 hilos) y luego, para
    serializar la respuesta, pide **otro** hilo; las dependencias con ``yield`` se cierran
    recién después. Si el commit quedara para ese momento, la transacción seguiría con su
    conexión y sus candados (``FOR UPDATE``) mientras espera hilo, y con los 40 hilos
    ocupados por requests que esperan ese candado o una conexión del pool, nadie avanza:
    la API se colgaba minutos con 100 inscripciones simultáneas (prueba de estabilidad del
    15-dic-2026). Confirmando aquí, la conexión y los candados se sueltan antes de soltar
    el hilo. Usarla en todos los routers: ``APIRouter(..., route_class=RutaTransaccional)``.
    """

    def __init__(self, path: str, endpoint: Callable[..., Any], **kwargs: Any) -> None:
        if not inspect.iscoroutinefunction(endpoint):
            endpoint = _confirmar_en_el_hilo(endpoint)
        super().__init__(path, endpoint, **kwargs)
