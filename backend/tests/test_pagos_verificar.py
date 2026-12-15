"""Verificar el pago sin esperar al webhook: POST /inscripciones/{id}/pagos/verificar."""

import secrets
from typing import Any

import ayudas as h
import pytest
from ayudas import URL
from ayudas_pagos import WEBHOOKS, PasarelaFalsa, evento, firmar
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.config import get_settings
from app.core.errors import ErrorPasarela
from app.db.session import SessionLocal
from app.modules.auth.models import Rol
from app.modules.inscripciones import pago_service
from app.modules.inscripciones.models.enums import MedioPago

Cabecera = dict[str, str]


@pytest.fixture(autouse=True)
def _con_periodo(periodo: int) -> int:
    return periodo


def _inscribir(client: TestClient, dni: str = "71234512") -> tuple[dict[str, Any], Cabecera]:
    _, cabecera = h.usuario()
    respuesta = client.post(URL, json=h.cuerpo(alumno={"dni": dni}), headers=cabecera)
    assert respuesta.status_code == 201, respuesta.json()
    return dict(respuesta.json()), cabecera


def _verificar(client: TestClient, inscripcion_id: int, cabecera: Cabecera | None = None) -> Any:
    return client.post(f"{URL}/{inscripcion_id}/pagos/verificar", headers=cabecera)


def _pagos() -> list[dict[str, Any]]:
    with SessionLocal() as db:
        filas = db.execute(
            text("SELECT mp_payment_id, estado, medio FROM pagos ORDER BY id")
        ).mappings()
        return [dict(f) for f in filas]


def _eventos() -> int:
    with SessionLocal() as db:
        return int(db.scalar(text("SELECT count(*) FROM webhook_eventos")) or 0)


def test_un_pago_aprobado_con_yape_confirma_la_inscripcion(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    creada, cabecera = _inscribir(client)
    pasarela.pago("5001", creada["id"], medio=MedioPago.YAPE_PASARELA)

    respuesta = _verificar(client, creada["id"], cabecera)

    assert respuesta.status_code == 200
    assert respuesta.json()["id"] == creada["id"]
    assert respuesta.json()["estado"] == "pendiente_examen"
    assert pasarela.busquedas == [str(creada["id"])]
    assert _pagos() == [{"mp_payment_id": "5001", "estado": "aprobado", "medio": "yape_pasarela"}]
    assert _eventos() == 0  # no es un evento de webhook


def test_sin_pagos_la_inscripcion_sigue_pendiente(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    creada, cabecera = _inscribir(client)
    respuesta = _verificar(client, creada["id"], cabecera)
    assert respuesta.status_code == 200
    assert respuesta.json()["estado"] == "pendiente_pago"
    assert _pagos() == []


@pytest.mark.parametrize(
    ("estado_mp", "estado_pago"), [("rejected", "rechazado"), ("pending", "pendiente")]
)
def test_pago_rechazado_o_pendiente_no_confirma(
    client: TestClient, pasarela: PasarelaFalsa, estado_mp: str, estado_pago: str
) -> None:
    creada, cabecera = _inscribir(client)
    pasarela.pago("5002", creada["id"], estado=estado_mp, detalle=None)
    respuesta = _verificar(client, creada["id"], cabecera)
    assert respuesta.status_code == 200
    assert respuesta.json()["estado"] == "pendiente_pago"
    assert [p["estado"] for p in _pagos()] == [estado_pago]


def test_repetir_la_verificacion_es_idempotente(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    creada, cabecera = _inscribir(client)
    pasarela.pago("5003", creada["id"])
    assert _verificar(client, creada["id"], cabecera).status_code == 200
    segunda = _verificar(client, creada["id"], cabecera)
    assert segunda.status_code == 200
    assert segunda.json()["estado"] == "pendiente_examen"
    assert len(_pagos()) == 1
    assert len(pasarela.busquedas) == 1  # la segunda ya estaba pagada: no llamó a la pasarela


def test_verificar_despues_del_webhook_no_duplica_el_pago(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    creada, cabecera = _inscribir(client)
    pasarela.pago("5004", creada["id"])
    request_id = secrets.token_hex(8)
    r = client.post(
        f"{WEBHOOKS}?data.id=5004&type=payment&source_news=webhooks",
        json=evento("5004"),
        headers={"x-request-id": request_id, "x-signature": firmar("5004", request_id)},
    )
    assert r.status_code == 200, r.text
    assert _verificar(client, creada["id"], cabecera).status_code == 200
    assert len(_pagos()) == 1
    assert _pagos()[0]["estado"] == "aprobado"


def test_verificar_con_el_pago_ya_registrado_pendiente_lo_aprueba(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    creada, cabecera = _inscribir(client)
    pasarela.pago("5005", creada["id"], estado="in_process", detalle=None)
    _verificar(client, creada["id"], cabecera)
    assert [p["estado"] for p in _pagos()] == ["pendiente"]
    pasarela.pago("5005", creada["id"])  # ahora aprobado
    respuesta = _verificar(client, creada["id"], cabecera)
    assert respuesta.json()["estado"] == "pendiente_examen"
    assert [p["estado"] for p in _pagos()] == ["aprobado"]


def test_dos_pagos_aprobados_dejan_uno_aprobado_y_otro_por_devolver(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    creada, cabecera = _inscribir(client)
    pasarela.pago("5006", creada["id"])
    pasarela.pago("5007", creada["id"])
    respuesta = _verificar(client, creada["id"], cabecera)
    assert respuesta.json()["estado"] == "pendiente_examen"
    assert sorted(p["estado"] for p in _pagos()) == ["aprobado", "por_devolver"]


def test_una_inscripcion_ajena_o_inexistente_es_404(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    creada, _ = _inscribir(client)
    _, otro = h.usuario()
    ajena = _verificar(client, creada["id"], otro)
    inexistente = _verificar(client, 99999, otro)
    assert ajena.status_code == inexistente.status_code == 404
    assert pasarela.busquedas == []


def test_solo_el_apoderado_verifica(client: TestClient, pasarela: PasarelaFalsa) -> None:
    creada, _ = _inscribir(client)
    assert _verificar(client, creada["id"]).status_code == 401
    _, admin = h.usuario(Rol.ADMIN)
    assert _verificar(client, creada["id"], admin).status_code == 403


def test_una_inscripcion_ya_pagada_responde_200_sin_llamar_a_la_pasarela(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    creada, cabecera = _inscribir(client)
    with SessionLocal() as db:
        db.execute(
            # Una inscripción pagada siempre tiene código de carnet (ck_inscripciones_carnet),
            # de 22 caracteres como secrets.token_urlsafe(16) (ck_inscripciones_codigo_carnet).
            text(
                "UPDATE inscripciones SET estado = 'pendiente_examen',"
                " codigo_carnet = 'carnet-de-prueba-00001' WHERE id = :id"
            ),
            {"id": creada["id"]},
        )
        db.commit()
    respuesta = _verificar(client, creada["id"], cabecera)
    assert respuesta.status_code == 200
    assert respuesta.json()["estado"] == "pendiente_examen"
    assert pasarela.busquedas == []


def test_un_monto_distinto_deja_el_pago_por_devolver(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    creada, cabecera = _inscribir(client)
    pasarela.pago("5008", creada["id"], monto_centimos=100)
    respuesta = _verificar(client, creada["id"], cabecera)
    assert respuesta.json()["estado"] == "pendiente_pago"
    assert [p["estado"] for p in _pagos()] == ["por_devolver"]


def test_un_pago_tardio_de_una_reserva_vencida_se_aplica(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    creada, cabecera = _inscribir(client)
    h.vencer(creada["id"])
    pasarela.pago("5009", creada["id"])
    respuesta = _verificar(client, creada["id"], cabecera)
    assert respuesta.status_code == 200
    assert respuesta.json()["estado"] == "pendiente_examen"


def test_una_falla_de_mercado_pago_es_502_y_no_cambia_nada(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    creada, cabecera = _inscribir(client)
    pasarela.pago("5010", creada["id"])
    pasarela.error = ErrorPasarela()
    respuesta = _verificar(client, creada["id"], cabecera)
    assert respuesta.status_code == 502
    assert respuesta.json()["codigo"] == "ERROR_PASARELA"
    assert _pagos() == []
    pasarela.error = None
    assert (
        client.get(f"{URL}/{creada['id']}", headers=cabecera).json()["estado"] == "pendiente_pago"
    )


def test_la_verificacion_numero_once_en_un_minuto_es_429(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    creada, cabecera = _inscribir(client)
    for _ in range(10):
        assert _verificar(client, creada["id"], cabecera).status_code == 200
    r = _verificar(client, creada["id"], cabecera)
    assert r.status_code == 429
    assert r.json()["codigo"] == "DEMASIADOS_INTENTOS"
    assert len(pasarela.busquedas) == 10
    pago_service.limitador_verificacion.reiniciar()
    assert _verificar(client, creada["id"], cabecera).status_code == 200


def test_sin_credenciales_la_verificacion_no_esta_disponible(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "mp_access_token", "")
    creada, cabecera = _inscribir(client)
    respuesta = _verificar(client, creada["id"], cabecera)
    assert respuesta.status_code == 503
    assert respuesta.json()["codigo"] == "PAGO_NO_DISPONIBLE"
