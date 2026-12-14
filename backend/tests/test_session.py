from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.db import session as session_module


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
