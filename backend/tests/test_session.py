from collections.abc import Iterator
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from pydantic import BaseModel, field_serializer
from sqlalchemy.orm import Session

from app.db import session as session_module
from app.main import create_app


def test_fallo_al_confirmar_no_devuelve_exito() -> None:
    """Si el commit falla, el cliente debe recibir un error y no un 2xx."""

    class SesionQueFallaAlConfirmar:
        def commit(self) -> None:
            raise RuntimeError("violación de restricción")

        def rollback(self) -> None:
            pass

        def close(self) -> None:
            pass

    def get_db_falso() -> Iterator[SesionQueFallaAlConfirmar]:
        db = SesionQueFallaAlConfirmar()
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    # Mismo scope que DbSession.
    Sesion = Annotated[SesionQueFallaAlConfirmar, Depends(get_db_falso, scope="function")]

    app = FastAPI()

    @app.post("/crear", status_code=201)
    def crear(db: Sesion) -> dict[str, bool]:
        return {"creado": True}

    respuesta = TestClient(app, raise_server_exceptions=False).post("/crear")
    assert respuesta.status_code == 500


def test_alias_dbsession_usa_scope_function() -> None:
    dependencia = session_module.DbSession.__metadata__[0]
    assert dependencia.scope == "function"


def test_ruta_transaccional_confirma_y_suelta_la_conexion_antes_de_serializar() -> None:
    """FastAPI serializa la respuesta de un endpoint síncrono en OTRO hilo del threadpool y
    cierra las dependencias recién después. Si el commit esperara hasta ahí, la transacción
    retendría conexión y candados mientras espera hilo: con carga, deadlock (prueba de
    estabilidad del 15-dic-2026). RutaTransaccional confirma y cierra en el hilo del endpoint.
    """
    orden: list[str] = []

    class SesionQueAnota(Session):
        def commit(self) -> None:
            orden.append("commit")

        def close(self) -> None:
            orden.append("close")

    def get_db_falso() -> Iterator[Session]:
        yield SesionQueAnota()

    class Respuesta(BaseModel):
        ok: bool

        @field_serializer("ok")
        def _anotar(self, valor: bool) -> bool:
            orden.append("serializa")
            return valor

    router = APIRouter(route_class=session_module.RutaTransaccional)

    @router.post("/crear")
    def crear(db: Annotated[Session, Depends(get_db_falso, scope="function")]) -> Respuesta:
        orden.append("endpoint")
        return Respuesta(ok=True)

    app = FastAPI()
    app.include_router(router)
    assert TestClient(app).post("/crear").json() == {"ok": True}
    assert orden == ["endpoint", "commit", "close", "serializa"]


def test_si_el_endpoint_falla_no_confirma_y_suelta_la_conexion() -> None:
    orden: list[str] = []

    class SesionQueAnota(Session):
        def commit(self) -> None:
            orden.append("commit")

        def close(self) -> None:
            orden.append("close")

    def get_db_falso() -> Iterator[Session]:
        yield SesionQueAnota()

    router = APIRouter(route_class=session_module.RutaTransaccional)

    @router.post("/crear")
    def crear(db: Annotated[Session, Depends(get_db_falso, scope="function")]) -> None:
        raise RuntimeError("falla en el servicio")

    app = FastAPI()
    app.include_router(router)
    assert TestClient(app, raise_server_exceptions=False).post("/crear").status_code == 500
    assert orden == ["close"]


def test_todas_las_rutas_de_la_api_son_transaccionales() -> None:
    """Un router nuevo sin ``route_class=RutaTransaccional`` reabriría el deadlock."""

    def rutas(objeto: object) -> Iterator[APIRoute]:
        for hija in getattr(objeto, "routes", None) or []:
            if isinstance(hija, APIRoute):
                yield hija
            yield from rutas(hija)
        incluido = getattr(objeto, "original_router", None)  # FastAPI ≥ 0.16x
        if incluido is not None:
            yield from rutas(incluido)

    todas = {ruta.path: ruta for ruta in rutas(create_app())}
    assert len(todas) > 30
    sin_transaccion = sorted(
        path
        for path, ruta in todas.items()
        if not isinstance(ruta, session_module.RutaTransaccional) and path != "/api/v1/health"
    )
    assert sin_transaccion == []
