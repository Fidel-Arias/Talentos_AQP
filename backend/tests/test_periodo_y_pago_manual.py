"""Periodo editable desde el panel admin y datos del pago manual (RF-11, P-06, P-15)."""

import ayudas as h
import pytest
from ayudas import URL
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.modules.auth.models import Rol
from app.modules.inscripciones.models import Inscripcion

ADMIN = f"{URL}/admin/periodo"


def _periodo(**cambios: object) -> dict[str, object]:
    return {
        "fecha_inicio_clases": "2027-01-04",
        "fecha_corte_edad": "2027-01-04",
        "fecha_fin": "2027-12-20",
        "inscripciones_abiertas": True,
        **cambios,
    }


# --- Periodo --------------------------------------------------------------------------


@pytest.mark.usefixtures("periodo")
def test_el_admin_ve_y_cambia_el_periodo(client: TestClient) -> None:
    _, admin = h.usuario(Rol.ADMIN)
    antes = client.get(ADMIN, headers=admin).json()
    assert antes["fecha_inicio_clases"] == "2027-03-01"

    respuesta = client.patch(ADMIN, json=_periodo(), headers=admin)

    assert respuesta.status_code == 200, respuesta.json()
    assert respuesta.json() | {"id": 0} == {
        "id": 0,
        "nombre": "2027",
        "fecha_inicio_clases": "2027-01-04",
        "fecha_corte_edad": "2027-01-04",
        "fecha_fin": "2027-12-20",
        "minutos_reserva": 30,
        "inscripciones_abiertas": True,
    }
    oferta = client.get(f"{URL}/oferta").json()["periodo"]
    assert (oferta["fecha_inicio_clases"], oferta["fecha_corte_edad"]) == (
        "2027-01-04",
        "2027-01-04",
    )


@pytest.mark.usefixtures("periodo")
def test_cambiar_el_inicio_mueve_el_primer_dia_de_las_inscripciones_activas(
    client: TestClient,
) -> None:
    _, cabecera = h.usuario()
    activa = client.post(URL, json=h.cuerpo(), headers=cabecera).json()
    vencida = client.post(URL, json=h.cuerpo(alumno={"dni": "71234513"}), headers=cabecera).json()
    h.vencer(vencida["id"])
    with SessionLocal() as db:
        db.get_one(Inscripcion, vencida["id"]).estado = "vencida"
        db.commit()
    assert activa["fecha_inicio"] == "2027-03-01"

    _, admin = h.usuario(Rol.ADMIN)
    assert client.patch(ADMIN, json=_periodo(), headers=admin).status_code == 200

    assert client.get(f"{URL}/{activa['id']}", headers=cabecera).json()["fecha_inicio"] == (
        "2027-01-04"
    )
    with SessionLocal() as db:
        fechas = {i.id: i.fecha_inicio.isoformat() for i in db.scalars(select(Inscripcion))}
    assert fechas[vencida["id"]] == "2027-03-01"  # las vencidas no se tocan


@pytest.mark.usefixtures("periodo")
def test_cerrar_inscripciones_desde_el_panel(client: TestClient) -> None:
    _, admin = h.usuario(Rol.ADMIN)
    client.patch(ADMIN, json=_periodo(inscripciones_abiertas=False), headers=admin)

    _, cabecera = h.usuario()
    respuesta = client.post(URL, json=h.cuerpo(), headers=cabecera)
    assert respuesta.status_code == 409
    assert respuesta.json()["codigo"] == "INSCRIPCIONES_CERRADAS"


@pytest.mark.usefixtures("periodo")
def test_fin_antes_del_inicio_es_422(client: TestClient) -> None:
    _, admin = h.usuario(Rol.ADMIN)
    respuesta = client.patch(ADMIN, json=_periodo(fecha_fin="2027-01-01"), headers=admin)
    assert respuesta.status_code == 422
    assert respuesta.json()["codigo"] == "PERIODO_INVALIDO"


def test_sin_periodo_es_404(client: TestClient) -> None:
    _, admin = h.usuario(Rol.ADMIN)
    assert client.get(ADMIN, headers=admin).status_code == 404
    assert client.patch(ADMIN, json=_periodo(), headers=admin).status_code == 404


def test_el_periodo_es_solo_para_el_admin(client: TestClient) -> None:
    _, apoderado = h.usuario()
    assert client.get(ADMIN, headers=apoderado).status_code == 403
    assert client.patch(ADMIN, json=_periodo(), headers=apoderado).status_code == 403


# --- Pago manual ----------------------------------------------------------------------


def test_datos_de_pago_manual_configurados(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    ajustes = get_settings()
    monkeypatch.setattr(ajustes, "pago_titular", "Academia de prueba")
    monkeypatch.setattr(ajustes, "pago_yape", "900000000")
    monkeypatch.setattr(ajustes, "pago_banco", "BCP")
    monkeypatch.setattr(ajustes, "pago_cuenta", "1111")
    monkeypatch.setattr(ajustes, "pago_cci", "2222")
    _, cabecera = h.usuario()

    respuesta = client.get(f"{URL}/pago-manual", headers=cabecera)

    assert respuesta.status_code == 200
    assert respuesta.json() == {
        "titular": "Academia de prueba",
        "yape": "900000000",
        "banco": "BCP",
        "cuenta": "1111",
        "cci": "2222",
    }


def test_sin_configurar_devuelve_nulos(client: TestClient) -> None:
    _, cabecera = h.usuario()
    datos = client.get(f"{URL}/pago-manual", headers=cabecera).json()
    assert datos == dict.fromkeys(("titular", "yape", "banco", "cuenta", "cci"))


def test_pago_manual_exige_sesion(client: TestClient) -> None:
    assert client.get(f"{URL}/pago-manual").status_code == 401
