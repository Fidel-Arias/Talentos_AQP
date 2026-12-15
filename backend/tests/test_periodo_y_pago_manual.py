"""Periodo editable desde el panel admin y datos del pago manual (RF-11, P-06, P-15)."""

from datetime import timedelta

import ayudas as h
import pytest
from ayudas import URL
from fastapi.testclient import TestClient
from sqlalchemy import select, text

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.modules.auth.models import Rol
from app.modules.inscripciones.models import Inscripcion
from app.modules.inscripciones.service import hoy_en_lima

ADMIN = f"{URL}/admin/periodo"


def _periodo(**cambios: object) -> dict[str, object]:
    return {
        "fecha_inicio_clases": "2027-01-04",
        "fecha_corte_edad": "2027-01-04",
        "fecha_fin": "2027-12-20",
        "minutos_reserva": 30,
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
def test_los_minutos_de_reserva_se_guardan_y_solo_valen_para_reservas_nuevas(
    client: TestClient,
) -> None:
    _, cabecera = h.usuario()
    vieja = client.post(URL, json=h.cuerpo(), headers=cabecera).json()
    _, admin = h.usuario(Rol.ADMIN)

    respuesta = client.patch(ADMIN, json=_periodo(minutos_reserva=2880), headers=admin)

    assert respuesta.status_code == 200, respuesta.json()
    assert respuesta.json()["minutos_reserva"] == 2880
    assert client.get(ADMIN, headers=admin).json()["minutos_reserva"] == 2880
    assert client.get(f"{URL}/oferta").json()["periodo"]["minutos_reserva"] == 2880
    nueva = client.post(URL, json=h.cuerpo(alumno={"dni": "71234513"}), headers=cabecera).json()
    assert (
        client.get(f"{URL}/{vieja['id']}", headers=cabecera).json()["reserva_expira_en"]
        == (vieja["reserva_expira_en"])
    )
    with SessionLocal() as db:
        minutos = db.scalar(
            text(
                "SELECT round(extract(epoch FROM reserva_expira_en - creado_en) / 60)"
                " FROM inscripciones WHERE id = :id"
            ),
            {"id": nueva["id"]},
        )
    assert minutos == 2880


@pytest.mark.usefixtures("periodo")
@pytest.mark.parametrize("minutos", [9, 2881, 0, -5])
def test_minutos_de_reserva_fuera_de_rango_es_422(client: TestClient, minutos: int) -> None:
    _, admin = h.usuario(Rol.ADMIN)
    respuesta = client.patch(ADMIN, json=_periodo(minutos_reserva=minutos), headers=admin)
    assert respuesta.status_code == 422
    assert client.get(ADMIN, headers=admin).json()["minutos_reserva"] == 30


@pytest.mark.usefixtures("periodo")
@pytest.mark.parametrize("minutos", [10, 2880])
def test_minutos_de_reserva_en_los_limites(client: TestClient, minutos: int) -> None:
    _, admin = h.usuario(Rol.ADMIN)
    respuesta = client.patch(ADMIN, json=_periodo(minutos_reserva=minutos), headers=admin)
    assert respuesta.status_code == 200, respuesta.json()


@pytest.mark.usefixtures("periodo")
def test_los_minutos_de_reserva_son_obligatorios(client: TestClient) -> None:
    _, admin = h.usuario(Rol.ADMIN)
    cuerpo = _periodo()
    del cuerpo["minutos_reserva"]
    assert client.patch(ADMIN, json=cuerpo, headers=admin).status_code == 422


def _matricular(inscripcion_id: int) -> None:
    with SessionLocal() as db:
        db.execute(
            text(
                "UPDATE inscripciones SET estado = 'matriculada',"
                " codigo_carnet = substr(md5(random()::text), 1, 22),"
                " nivel_id = (SELECT min(id) FROM niveles),"
                " horario_id = (SELECT h.id FROM horarios h"
                "   WHERE h.franja_id = inscripciones.franja_id ORDER BY h.id LIMIT 1)"
                " WHERE id = :id"
            ),
            {"id": inscripcion_id},
        )
        db.commit()


def _fecha_de(inscripcion_id: int) -> str:
    with SessionLocal() as db:
        return db.get_one(Inscripcion, inscripcion_id).fecha_inicio.isoformat()


def test_cambiar_el_inicio_mueve_a_la_matriculada_que_aun_no_empezo(
    client: TestClient, periodo: int
) -> None:
    _, cabecera = h.usuario()
    matriculada = client.post(URL, json=h.cuerpo(), headers=cabecera).json()
    _matricular(matriculada["id"])
    assert _fecha_de(matriculada["id"]) == "2027-03-01"

    _, admin = h.usuario(Rol.ADMIN)
    assert client.patch(ADMIN, json=_periodo(), headers=admin).status_code == 200

    assert _fecha_de(matriculada["id"]) == "2027-01-04"


def test_cambiar_el_inicio_no_mueve_a_la_matriculada_que_ya_asiste(
    client: TestClient, periodo: int
) -> None:
    pasado = (hoy_en_lima() - timedelta(days=10)).isoformat()
    with SessionLocal() as db:
        db.execute(
            text("UPDATE periodos SET fecha_inicio_clases = :f WHERE id = :id"),
            {"f": pasado, "id": periodo},
        )
        db.commit()
    _, cabecera = h.usuario()
    matriculada = client.post(URL, json=h.cuerpo(), headers=cabecera).json()
    pendiente = client.post(URL, json=h.cuerpo(alumno={"dni": "71234513"}), headers=cabecera).json()
    _matricular(matriculada["id"])
    with SessionLocal() as db:
        db.execute(
            text("UPDATE inscripciones SET fecha_inicio = :f WHERE id IN (:a, :b)"),
            {"f": pasado, "a": matriculada["id"], "b": pendiente["id"]},
        )
        db.commit()

    _, admin = h.usuario(Rol.ADMIN)
    respuesta = client.patch(ADMIN, json=_periodo(), headers=admin)

    assert respuesta.status_code == 200, respuesta.json()
    assert _fecha_de(matriculada["id"]) == pasado  # ya asiste: conserva su fecha
    assert _fecha_de(pendiente["id"]) == "2027-01-04"  # la activa sí se mueve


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
        "pago_en_linea": False,
    }


def test_sin_configurar_devuelve_nulos(client: TestClient) -> None:
    _, cabecera = h.usuario()
    datos = client.get(f"{URL}/pago-manual", headers=cabecera).json()
    assert datos == dict.fromkeys(("titular", "yape", "banco", "cuenta", "cci")) | {
        "pago_en_linea": False
    }


@pytest.mark.parametrize(
    ("token", "secreto", "esperado"),
    [("", "", False), ("tok", "", False), ("", "sec", False), ("tok", "sec", True)],
)
def test_pago_en_linea_solo_con_token_y_secreto_del_webhook(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, token: str, secreto: str, esperado: bool
) -> None:
    ajustes = get_settings()
    monkeypatch.setattr(ajustes, "mp_access_token", token)
    monkeypatch.setattr(ajustes, "mp_webhook_secret", secreto)
    _, cabecera = h.usuario()

    respuesta = client.get(f"{URL}/pago-manual", headers=cabecera)

    assert respuesta.json()["pago_en_linea"] is esperado
    assert "tok" not in respuesta.text
    assert "sec" not in respuesta.text


def test_pago_manual_exige_sesion(client: TestClient) -> None:
    assert client.get(f"{URL}/pago-manual").status_code == 401
