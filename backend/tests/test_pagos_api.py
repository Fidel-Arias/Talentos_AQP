"""Pagar una inscripción con Checkout Pro (VG-9): POST /inscripciones/{id}/pagos."""

from typing import Any

import ayudas as h
import pytest
from ayudas import URL
from ayudas_pagos import INIT_POINT, PasarelaFalsa
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.config import get_settings
from app.core.errors import ErrorPasarela
from app.db.session import SessionLocal
from app.modules.auth.models import Rol
from app.modules.inscripciones.service import hoy_en_lima

Cabecera = dict[str, str]


def _inscribir(client: TestClient, dni: str = "71234512") -> tuple[dict[str, Any], Cabecera]:
    _, cabecera = h.usuario()
    respuesta = client.post(URL, json=h.cuerpo(alumno={"dni": dni}), headers=cabecera)
    assert respuesta.status_code == 201, respuesta.json()
    return dict(respuesta.json()), cabecera


def _estado(inscripcion_id: int, estado: str) -> None:
    with SessionLocal() as db:
        db.execute(
            text("UPDATE inscripciones SET estado = :e WHERE id = :id"),
            {"e": estado, "id": inscripcion_id},
        )
        db.commit()


def _pagar_a_mano(client: TestClient, inscripcion_id: int) -> None:
    _, admin = h.usuario(Rol.ADMIN)
    cuerpo = {
        "medio": "yape_directo",
        "numero_operacion": "12345678",
        "fecha_operacion": hoy_en_lima().isoformat(),
        "monto_centimos": 21000,
    }
    r = client.post(
        f"{URL}/admin/inscripciones/{inscripcion_id}/pago-manual", json=cuerpo, headers=admin
    )
    assert r.status_code == 200, r.json()


def _anular(client: TestClient, inscripcion_id: int) -> None:
    _, admin = h.usuario(Rol.ADMIN)
    r = client.post(
        f"{URL}/admin/inscripciones/{inscripcion_id}/anulacion", json={"motivo": "x"}, headers=admin
    )
    assert r.status_code == 200, r.json()


def _pagos() -> int:
    with SessionLocal() as db:
        return int(db.scalar(text("SELECT count(*) FROM pagos")) or 0)


@pytest.fixture(autouse=True)
def _con_periodo(periodo: int) -> int:
    return periodo


def test_crea_la_preferencia_y_devuelve_el_init_point(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    creada, cabecera = _inscribir(client)

    respuesta = client.post(f"{URL}/{creada['id']}/pagos", headers=cabecera)

    assert respuesta.status_code == 201
    assert respuesta.json() == {"init_point": INIT_POINT}
    (solicitud,) = pasarela.preferencias
    assert solicitud.inscripcion_id == creada["id"]
    assert solicitud.monto_centimos == 21000  # matrícula + plan, calculado por el servidor
    assert solicitud.url_publica == get_settings().url_publica
    assert solicitud.expira_en.isoformat() == creada["reserva_expira_en"].replace("Z", "+00:00")
    # Sin nombre ni DNI del menor en lo que ve Mercado Pago.
    assert solicitud.titulo == f"Matrícula 2027 {creada['codigo']}"
    assert "Ana" not in solicitud.titulo
    assert "71234512" not in solicitud.titulo
    # El medio no se conoce hasta el webhook: no se crea ningún pago.
    assert _pagos() == 0


def test_inscripcion_ajena_o_inexistente_es_404(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    creada, _ = _inscribir(client)
    _, otro = h.usuario()
    ajena = client.post(f"{URL}/{creada['id']}/pagos", headers=otro)
    inexistente = client.post(f"{URL}/99999/pagos", headers=otro)
    assert ajena.status_code == inexistente.status_code == 404
    assert ajena.json() == inexistente.json()
    assert pasarela.preferencias == []


def test_solo_el_apoderado_paga(client: TestClient, pasarela: PasarelaFalsa) -> None:
    creada, _ = _inscribir(client)
    ruta = f"{URL}/{creada['id']}/pagos"
    assert client.post(ruta).status_code == 401
    _, admin = h.usuario(Rol.ADMIN)
    assert client.post(ruta, headers=admin).status_code == 403


def test_una_reserva_vencida_es_410(client: TestClient, pasarela: PasarelaFalsa) -> None:
    creada, cabecera = _inscribir(client)
    h.vencer(creada["id"])  # vencida por el reloj, aunque la limpieza aún no la marcó
    respuesta = client.post(f"{URL}/{creada['id']}/pagos", headers=cabecera)
    assert respuesta.status_code == 410
    assert respuesta.json()["codigo"] == "RESERVA_VENCIDA"
    _estado(creada["id"], "vencida")
    assert client.post(f"{URL}/{creada['id']}/pagos", headers=cabecera).status_code == 410
    assert pasarela.preferencias == []


@pytest.mark.parametrize("estado", ["pendiente_examen", "anulada"])
def test_otro_estado_es_409(client: TestClient, pasarela: PasarelaFalsa, estado: str) -> None:
    creada, cabecera = _inscribir(client)
    if estado == "anulada":
        _anular(client, creada["id"])
    else:
        _pagar_a_mano(client, creada["id"])
    respuesta = client.post(f"{URL}/{creada['id']}/pagos", headers=cabecera)
    assert respuesta.status_code == 409
    assert respuesta.json()["codigo"] == "ESTADO_NO_PERMITE"
    assert pasarela.preferencias == []


def test_sin_credenciales_el_pago_no_esta_disponible(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "mp_access_token", "")
    creada, cabecera = _inscribir(client)
    respuesta = client.post(f"{URL}/{creada['id']}/pagos", headers=cabecera)
    assert respuesta.status_code == 503
    assert respuesta.json()["codigo"] == "PAGO_NO_DISPONIBLE"


def test_con_token_pero_sin_secreto_del_webhook_el_pago_no_esta_disponible(
    client: TestClient, pasarela: PasarelaFalsa, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Se cobraría y la inscripción nunca se confirmaría: no se crea la preferencia."""
    monkeypatch.setattr(get_settings(), "mp_access_token", "token-de-prueba")
    monkeypatch.setattr(get_settings(), "mp_webhook_secret", "")
    creada, cabecera = _inscribir(client)
    respuesta = client.post(f"{URL}/{creada['id']}/pagos", headers=cabecera)
    assert respuesta.status_code == 503
    assert respuesta.json()["codigo"] == "PAGO_NO_DISPONIBLE"
    assert pasarela.preferencias == []


def test_una_falla_de_mercado_pago_es_502(client: TestClient, pasarela: PasarelaFalsa) -> None:
    creada, cabecera = _inscribir(client)
    pasarela.error = ErrorPasarela()
    respuesta = client.post(f"{URL}/{creada['id']}/pagos", headers=cabecera)
    assert respuesta.status_code == 502
    assert respuesta.json()["codigo"] == "ERROR_PASARELA"
    assert _pagos() == 0


def test_la_conexion_se_libera_antes_de_llamar_a_mercado_pago(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    """La llamada saliente (hasta 10 s) no debe tener ocupada una conexión del pool."""
    from app.db.session import engine

    creada, cabecera = _inscribir(client)
    antes = engine.pool.checkedout()  # type: ignore[attr-defined]
    durante: list[int] = []
    crear = pasarela.crear_preferencia

    def espiar(solicitud: Any) -> str:
        durante.append(engine.pool.checkedout())  # type: ignore[attr-defined]
        return str(crear(solicitud))

    pasarela.crear_preferencia = espiar  # type: ignore[method-assign]

    assert client.post(f"{URL}/{creada['id']}/pagos", headers=cabecera).status_code == 201
    assert durante == [antes]


def test_el_sexto_intento_de_pago_en_un_minuto_es_429(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    creada, cabecera = _inscribir(client)
    for _ in range(5):
        assert client.post(f"{URL}/{creada['id']}/pagos", headers=cabecera).status_code == 201
    sexto = client.post(f"{URL}/{creada['id']}/pagos", headers=cabecera)
    assert sexto.status_code == 429
    assert sexto.json()["codigo"] == "DEMASIADOS_INTENTOS"
    assert len(pasarela.preferencias) == 5  # el sexto no llegó a Mercado Pago

    # Otro apoderado no se ve afectado.
    otra, otra_cabecera = _inscribir(client, "71234513")
    assert client.post(f"{URL}/{otra['id']}/pagos", headers=otra_cabecera).status_code == 201


def test_el_limite_de_pagos_se_revisa_antes_de_tocar_la_base(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    from app.modules.inscripciones import pago_service

    creada, cabecera = _inscribir(client)
    for _ in range(5):
        client.post(f"{URL}/{creada['id']}/pagos", headers=cabecera)
    # Incluso con una inscripción inexistente, el límite responde primero.
    r = client.post(f"{URL}/999999/pagos", headers=cabecera)
    assert r.status_code == 429
    pago_service.limitador_pagos.reiniciar()
    assert client.post(f"{URL}/999999/pagos", headers=cabecera).status_code == 404
