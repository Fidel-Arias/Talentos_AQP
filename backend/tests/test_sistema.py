from fastapi import APIRouter
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.core.errors import CupoAgotado
from app.main import create_app


def test_health(client: TestClient) -> None:
    respuesta = client.get("/api/v1/health")
    assert respuesta.status_code == 200
    assert respuesta.json() == {"estado": "ok"}


def test_ruta_inexistente_usa_formato_unico(client: TestClient) -> None:
    respuesta = client.get("/api/v1/no-existe")
    assert respuesta.status_code == 404
    assert respuesta.json()["codigo"] == "NO_ENCONTRADO"


def _app_con_rutas_de_prueba() -> TestClient:
    app = create_app()
    router = APIRouter()

    class Entrada(BaseModel):
        dni: str

    @router.get("/prueba/cupo")
    def lanzar_cupo() -> None:
        raise CupoAgotado()

    @router.post("/prueba/validacion")
    def validar(entrada: Entrada) -> Entrada:
        return entrada

    app.include_router(router)
    return TestClient(app)


def test_error_de_dominio_se_traduce() -> None:
    respuesta = _app_con_rutas_de_prueba().get("/prueba/cupo")
    assert respuesta.status_code == 409
    assert respuesta.json() == {
        "codigo": "CUPO_AGOTADO",
        "mensaje": "La franja ya no tiene cupos disponibles.",
    }


def test_error_de_validacion_se_traduce() -> None:
    respuesta = _app_con_rutas_de_prueba().post("/prueba/validacion", json={})
    assert respuesta.status_code == 422
    cuerpo = respuesta.json()
    assert cuerpo["codigo"] == "DATOS_INVALIDOS"
    assert cuerpo["detalle"][0]["campo"] == "dni"
