"""Webhook de Mercado Pago (VG-9): firma, idempotencia y conciliación del pago."""

import contextlib
import json
import logging
import secrets
import threading
from typing import Any, cast

import ayudas as h
import pytest
from ayudas import CAPACIDAD, URL
from ayudas_pagos import SECRETO, WEBHOOKS, PasarelaFalsa, evento, firmar, instalar
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.errors import ErrorPasarela
from app.db.session import SessionLocal
from app.main import create_app
from app.modules.auth.models import Rol
from app.modules.inscripciones import pago_service, repository
from app.modules.inscripciones.models import Pago
from app.modules.inscripciones.service import hoy_en_lima

pytestmark = pytest.mark.usefixtures("secreto_webhook")

Cabecera = dict[str, str]
Inscrita = tuple[dict[str, Any], Cabecera]


@pytest.fixture(autouse=True)
def _logs_de_la_app() -> None:
    """El ``fileConfig`` de Alembic (conftest) deshabilita los loggers ya creados."""
    for nombre, logger in logging.root.manager.loggerDict.items():
        if nombre.startswith("app.") and isinstance(logger, logging.Logger):
            logger.disabled = False


@pytest.fixture(autouse=True)
def _con_periodo(periodo: int) -> int:
    return periodo


# --- Ayudas -------------------------------------------------------------------------------


def _inscribir(client: TestClient, dni: str = "71234512") -> Inscrita:
    _, cabecera = h.usuario()
    respuesta = client.post(URL, json=h.cuerpo(alumno={"dni": dni}), headers=cabecera)
    assert respuesta.status_code == 201, respuesta.json()
    return dict(respuesta.json()), cabecera


def _notificar(
    client: TestClient,
    pago_id: str,
    *,
    cuerpo: Any = None,
    request_id: str | None = None,
    firma: str | None = None,
    secreto: str = SECRETO,
    query: str | None = None,
    bruto: bytes | None = None,
) -> Any:
    request_id = request_id or secrets.token_hex(8)
    cabeceras = {
        "x-request-id": request_id,
        "x-signature": firma if firma is not None else firmar(pago_id, request_id, secreto=secreto),
        "content-type": "application/json",
    }
    contenido = bruto if bruto is not None else json.dumps(cuerpo or evento(pago_id)).encode()
    return client.post(
        f"{WEBHOOKS}?{query or f'data.id={pago_id}&type=payment'}",
        content=contenido,
        headers=cabeceras,
    )


def _filas(sql: str, **parametros: Any) -> list[dict[str, Any]]:
    with SessionLocal() as db:
        return [dict(f._mapping) for f in db.execute(text(sql), parametros)]


def _pagos(inscripcion_id: int | None = None) -> list[dict[str, Any]]:
    return _filas(
        "SELECT * FROM pagos WHERE CAST(:i AS bigint) IS NULL OR inscripcion_id = :i ORDER BY id",
        i=inscripcion_id,
    )


def _inscripcion(inscripcion_id: int) -> dict[str, Any]:
    return _filas("SELECT * FROM inscripciones WHERE id = :i", i=inscripcion_id)[0]


def _eventos() -> list[dict[str, Any]]:
    return _filas("SELECT * FROM webhook_eventos ORDER BY id")


def _estados(inscripcion_id: int) -> list[str]:
    return [p["estado"] for p in _pagos(inscripcion_id)]


def _aprobada(inscripcion: dict[str, Any], pasarela: PasarelaFalsa, pago_id: str = "5001") -> None:
    pasarela.pago(pago_id, inscripcion["id"])


# --- Firma --------------------------------------------------------------------------------


def test_una_notificacion_sin_firma_es_401_y_no_guarda_nada(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    creada, _ = _inscribir(client)
    _aprobada(creada, pasarela)
    respuesta = client.post(f"{WEBHOOKS}?data.id=5001&type=payment", json=evento("5001"))
    assert respuesta.status_code == 401
    assert respuesta.json()["codigo"] == "FIRMA_INVALIDA"
    assert _eventos() == [] and _pagos() == [] and pasarela.consultas == []


@pytest.mark.parametrize("caso", ["secreto", "request_id", "data_id", "mal_formada"])
def test_una_firma_invalida_es_401(client: TestClient, pasarela: PasarelaFalsa, caso: str) -> None:
    creada, _ = _inscribir(client)
    _aprobada(creada, pasarela)
    request_id = "abc123"
    firmas = {
        "secreto": firmar("5001", request_id, secreto="otro-secreto"),
        "request_id": firmar("5001", "otra-solicitud"),
        "data_id": firmar("9999", request_id),
        "mal_formada": "basura",
    }
    respuesta = _notificar(client, "5001", request_id=request_id, firma=firmas[caso])
    assert respuesta.status_code == 401
    assert _eventos() == [] and _pagos() == [] and pasarela.consultas == []
    assert _inscripcion(creada["id"])["estado"] == "pendiente_pago"


def test_sin_secreto_configurado_no_se_acepta_nada(
    client: TestClient, pasarela: PasarelaFalsa, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "mp_webhook_secret", "")
    # Ni siquiera una firma calculada con el secreto vacío.
    respuesta = _notificar(client, "5001", secreto="")
    assert respuesta.status_code == 503
    assert respuesta.json()["codigo"] == "PAGO_NO_DISPONIBLE"
    assert _eventos() == [] and pasarela.consultas == []


def test_el_id_del_pago_sale_de_la_consulta_firmada_no_del_cuerpo(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    creada, _ = _inscribir(client)
    _aprobada(creada, pasarela, "5001")
    # El cuerpo no está firmado: un atacante podría poner cualquier id.
    respuesta = _notificar(client, "5001", cuerpo=evento("7777"))
    assert respuesta.status_code == 200
    assert pasarela.consultas == ["5001"]
    assert _eventos()[0]["payload"]["data"] == {"id": "5001"}
    assert _eventos()[0]["mp_payment_id"] == "5001"


# --- Notificaciones que no se procesan ----------------------------------------------------


@pytest.mark.parametrize(
    "cuerpo",
    [
        {"id": 1, "type": "merchant_order", "data": {"id": "5001"}},
        {"id": 1, "type": "topic_card_data", "data": {"id": "5001"}},
        {"id": 1, "data": {"id": "5001"}},
        {"id": 1},
    ],
)
def test_lo_que_no_es_un_pago_se_ignora_con_200(
    client: TestClient, pasarela: PasarelaFalsa, cuerpo: dict[str, Any]
) -> None:
    respuesta = _notificar(client, "5001", cuerpo=cuerpo, query="data.id=5001")
    assert respuesta.status_code == 200
    assert _eventos() == [] and pasarela.consultas == []


def test_sin_data_id_se_ignora_con_200(client: TestClient, pasarela: PasarelaFalsa) -> None:
    request_id = "abc123"
    respuesta = client.post(
        f"{WEBHOOKS}?type=payment",
        json={"type": "payment"},
        headers={"x-request-id": request_id, "x-signature": firmar(None, request_id)},
    )
    assert respuesta.status_code == 200
    assert _eventos() == [] and pasarela.consultas == []


@pytest.mark.parametrize("id_pago", ["abc", "12 34", "1" * 40, "../x"])
def test_un_id_de_pago_que_no_es_numerico_se_ignora(
    client: TestClient, pasarela: PasarelaFalsa, id_pago: str
) -> None:
    respuesta = _notificar(client, id_pago, query=f"data.id={id_pago}&type=payment")
    assert respuesta.status_code == 200
    assert _eventos() == [] and pasarela.consultas == []


@pytest.mark.parametrize(
    "bruto", [b"", b"no es json", b"[1, 2]", b'"texto"', b"123", b"null", b'{"id": {"a": 1}}']
)
def test_un_cuerpo_ausente_o_raro_no_da_500(
    client: TestClient, pasarela: PasarelaFalsa, bruto: bytes
) -> None:
    creada, _ = _inscribir(client)
    _aprobada(creada, pasarela)
    respuesta = _notificar(client, "5001", bruto=bruto)
    # El tipo viene en la consulta (type=payment): se concilia igual con el cuerpo vacío.
    assert respuesta.status_code == 200
    assert _estados(creada["id"]) == ["aprobado"]


# --- Pago aprobado ------------------------------------------------------------------------


def test_un_pago_aprobado_matricula_a_la_inscripcion(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    creada, cabecera = _inscribir(client)
    _aprobada(creada, pasarela)

    respuesta = _notificar(client, "5001", cuerpo=evento("5001", 111))

    assert respuesta.status_code == 200
    (pago,) = _pagos(creada["id"])
    assert pago["estado"] == "aprobado"
    assert pago["medio"] == "tarjeta_pasarela"
    assert pago["mp_payment_id"] == "5001"
    assert pago["monto_centimos"] == pago["monto_confirmado_centimos"] == 21000
    assert pago["mp_status_detail"] == "accredited"
    assert pago["aprobado_en"] is not None
    inscripcion = _inscripcion(creada["id"])
    assert inscripcion["estado"] == "pendiente_examen"
    assert len(inscripcion["codigo_carnet"]) == 22
    (registro,) = _eventos()
    assert registro["evento_id"] == "111"
    assert registro["tipo"] == "payment"
    assert registro["mp_payment_id"] == "5001"
    assert registro["procesado_en"] is not None
    assert client.get(f"{URL}/{creada['id']}", headers=cabecera).json()["estado"] == (
        "pendiente_examen"
    )


def test_yape_queda_con_su_medio(client: TestClient, pasarela: PasarelaFalsa) -> None:
    from app.modules.inscripciones.models.enums import MedioPago

    creada, _ = _inscribir(client)
    pasarela.pago("5001", creada["id"], medio=MedioPago.YAPE_PASARELA)
    _notificar(client, "5001")
    assert _pagos(creada["id"])[0]["medio"] == "yape_pasarela"


def test_el_payload_guardado_no_tiene_datos_del_pagador(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    creada, _ = _inscribir(client)
    _aprobada(creada, pasarela)
    cuerpo = evento(
        "5001",
        222,
        payer={"email": "padre@ejemplo.pe", "identification": {"number": "12345678"}},
        card={"last_four_digits": "1234"},
    )
    _notificar(client, "5001", cuerpo=cuerpo)
    assert _eventos()[0]["payload"] == {
        "id": 222,
        "type": "payment",
        "action": "payment.updated",
        "data": {"id": "5001"},
        "live_mode": False,
        "date_created": "2026-12-15T10:00:00Z",
    }


def test_el_evento_sin_id_usa_el_request_id_y_se_acota(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    creada, _ = _inscribir(client)
    _aprobada(creada, pasarela)
    _notificar(client, "5001", cuerpo={"type": "payment"}, request_id="req-" + "x" * 100)
    assert _eventos()[0]["evento_id"] == ("req-" + "x" * 100)[:60]


def test_un_evento_repetido_no_duplica_nada(client: TestClient, pasarela: PasarelaFalsa) -> None:
    creada, _ = _inscribir(client)
    _aprobada(creada, pasarela)
    for _ in range(3):
        assert _notificar(client, "5001", cuerpo=evento("5001", 333)).status_code == 200
    assert len(_eventos()) == 1
    assert _estados(creada["id"]) == ["aprobado"]
    assert _inscripcion(creada["id"])["estado"] == "pendiente_examen"


def test_dos_eventos_distintos_del_mismo_pago_dejan_un_solo_pago(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    creada, _ = _inscribir(client)
    _aprobada(creada, pasarela)
    _notificar(client, "5001", cuerpo=evento("5001", 1))
    codigo = _inscripcion(creada["id"])["codigo_carnet"]
    _notificar(client, "5001", cuerpo=evento("5001", 2))
    assert len(_eventos()) == 2
    assert _estados(creada["id"]) == ["aprobado"]
    assert _inscripcion(creada["id"])["codigo_carnet"] == codigo


def test_dos_notificaciones_simultaneas_del_mismo_pago(
    pasarela: PasarelaFalsa, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Fuerza el peor momento: las dos buscan el pago antes de que cualquiera lo inserte.
    # Con el bloqueo de la inscripción solo una llega a la vez y la espera vence sola.
    encuentro = threading.Barrier(2)
    buscar = repository.pago_por_mp_id

    def buscar_y_esperar(db: Session, mp_payment_id: str) -> Pago | None:
        encontrado = buscar(db, mp_payment_id)
        with contextlib.suppress(threading.BrokenBarrierError):
            encuentro.wait(timeout=1)
        return encontrado

    monkeypatch.setattr(repository, "pago_por_mp_id", buscar_y_esperar)
    app = create_app()
    instalar(app, pasarela)
    with TestClient(app, base_url="https://testserver") as cliente:
        creada, _ = _inscribir(cliente)
    _aprobada(creada, pasarela)
    # Las dos consultas a Mercado Pago terminan a la vez: se pisan al escribir.
    pasarela.barrera = threading.Barrier(2)
    barrera = threading.Barrier(2)
    resultados: list[int] = []
    candado = threading.Lock()

    def notificar(evento_id: int) -> None:
        with TestClient(app, base_url="https://testserver") as cliente:
            barrera.wait()
            respuesta = _notificar(cliente, "5001", cuerpo=evento("5001", evento_id))
        with candado:
            resultados.append(respuesta.status_code)

    hilos = [threading.Thread(target=notificar, args=(i,)) for i in (1, 2)]
    for hilo in hilos:
        hilo.start()
    for hilo in hilos:
        hilo.join(timeout=60)

    assert resultados == [200, 200]
    assert _estados(creada["id"]) == ["aprobado"]
    assert _inscripcion(creada["id"])["estado"] == "pendiente_examen"
    assert len(_eventos()) == 2


# --- Rechazado y pendiente ----------------------------------------------------------------


@pytest.mark.parametrize("estado_mp", ["rejected", "cancelled"])
def test_un_pago_rechazado_deja_la_reserva_para_reintentar(
    client: TestClient, pasarela: PasarelaFalsa, estado_mp: str
) -> None:
    creada, _ = _inscribir(client)
    pasarela.pago("5001", creada["id"], estado_mp, detalle="cc_rejected_insufficient_amount")
    assert _notificar(client, "5001").status_code == 200
    (pago,) = _pagos(creada["id"])
    assert pago["estado"] == "rechazado"
    assert pago["mp_status_detail"] == "cc_rejected_insufficient_amount"
    assert _inscripcion(creada["id"])["estado"] == "pendiente_pago"

    # El segundo intento (otro pago de Mercado Pago) sí se aprueba.
    _aprobada(creada, pasarela, "5002")
    _notificar(client, "5002")
    assert _estados(creada["id"]) == ["rechazado", "aprobado"]
    assert _inscripcion(creada["id"])["estado"] == "pendiente_examen"


@pytest.mark.parametrize("estado_mp", ["pending", "in_process", "authorized", "in_mediation"])
def test_un_pago_en_proceso_queda_pendiente_y_luego_se_aprueba(
    client: TestClient, pasarela: PasarelaFalsa, estado_mp: str
) -> None:
    creada, _ = _inscribir(client)
    pasarela.pago("5001", creada["id"], estado_mp, detalle="pending_contingency")
    _notificar(client, "5001")
    assert _estados(creada["id"]) == ["pendiente"]
    assert _inscripcion(creada["id"])["estado"] == "pendiente_pago"

    _aprobada(creada, pasarela)
    _notificar(client, "5001")
    # La misma fila pasa a aprobada: no se crea otro pago.
    (pago,) = _pagos(creada["id"])
    assert pago["estado"] == "aprobado"
    assert _inscripcion(creada["id"])["estado"] == "pendiente_examen"


def test_un_pendiente_puede_resolverse_como_rechazado(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    creada, _ = _inscribir(client)
    pasarela.pago("5001", creada["id"], "pending")
    _notificar(client, "5001")
    pasarela.pago("5001", creada["id"], "rejected", detalle="cc_rejected_other_reason")
    _notificar(client, "5001")
    (pago,) = _pagos(creada["id"])
    assert (pago["estado"], pago["mp_status_detail"]) == ("rechazado", "cc_rejected_other_reason")


def test_un_segundo_pendiente_no_se_inserta_ni_da_500(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    creada, _ = _inscribir(client)
    pasarela.pago("5001", creada["id"], "pending")
    pasarela.pago("5002", creada["id"], "in_process")
    _notificar(client, "5001")
    assert _notificar(client, "5002").status_code == 200
    (pago,) = _pagos(creada["id"])
    assert pago["mp_payment_id"] == "5001"
    # Cuando el segundo se resuelve, sí queda registrado.
    pasarela.pago("5002", creada["id"], "rejected")
    _notificar(client, "5002")
    assert sorted(_estados(creada["id"])) == ["pendiente", "rechazado"]


def test_un_aprobado_con_otro_pendiente_se_registra(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    creada, _ = _inscribir(client)
    pasarela.pago("5001", creada["id"], "pending")
    _aprobada(creada, pasarela, "5002")
    _notificar(client, "5001")
    _notificar(client, "5002")
    assert _estados(creada["id"]) == ["pendiente", "aprobado"]
    assert _inscripcion(creada["id"])["estado"] == "pendiente_examen"
    # El pendiente se aprueba después: ya está pagada, va a devolución.
    _aprobada(creada, pasarela, "5001")
    _notificar(client, "5001")
    assert _estados(creada["id"]) == ["por_devolver", "aprobado"]


# --- Notificaciones tardías o fuera de orden ----------------------------------------------


@pytest.mark.parametrize("estado_mp", ["pending", "in_process", "rejected", "cancelled"])
def test_lo_que_llega_tarde_no_cambia_un_pago_aprobado(
    client: TestClient, pasarela: PasarelaFalsa, estado_mp: str
) -> None:
    creada, _ = _inscribir(client)
    _aprobada(creada, pasarela)
    _notificar(client, "5001")
    pasarela.pago("5001", creada["id"], estado_mp)
    assert _notificar(client, "5001").status_code == 200
    (pago,) = _pagos(creada["id"])
    assert pago["estado"] == "aprobado"
    assert pago["mp_status_detail"] == "accredited"
    assert _inscripcion(creada["id"])["estado"] == "pendiente_examen"


def test_un_rechazado_no_vuelve_a_pendiente(client: TestClient, pasarela: PasarelaFalsa) -> None:
    creada, _ = _inscribir(client)
    pasarela.pago("5001", creada["id"], "rejected")
    _notificar(client, "5001")
    pasarela.pago("5001", creada["id"], "pending")
    _notificar(client, "5001")
    assert _estados(creada["id"]) == ["rechazado"]


@pytest.mark.parametrize("estado_mp", ["refunded", "charged_back", "algo_nuevo"])
def test_devoluciones_y_estados_desconocidos_no_cambian_nada(
    client: TestClient, pasarela: PasarelaFalsa, caplog: pytest.LogCaptureFixture, estado_mp: str
) -> None:
    creada, _ = _inscribir(client)
    _aprobada(creada, pasarela)
    _notificar(client, "5001")
    pasarela.pago("5001", creada["id"], estado_mp)
    with caplog.at_level(logging.WARNING):
        assert _notificar(client, "5001").status_code == 200
    assert _estados(creada["id"]) == ["aprobado"]  # la devolución es VG-28
    assert estado_mp in caplog.text
    # Sin pago previo tampoco se crea nada.
    otra, _ = _inscribir(client, "71234513")
    pasarela.pago("5002", otra["id"], estado_mp)
    assert _notificar(client, "5002").status_code == 200
    assert _pagos(otra["id"]) == []


# --- Pagos que no se pueden aplicar -------------------------------------------------------


def test_un_pago_inexistente_se_ignora_con_200(client: TestClient, pasarela: PasarelaFalsa) -> None:
    # El simulador del panel de Mercado Pago manda un id inventado.
    assert _notificar(client, "123456").status_code == 200
    assert pasarela.consultas == ["123456"]
    assert _pagos() == []
    assert _eventos()[0]["procesado_en"] is not None


@pytest.mark.parametrize("referencia", [None, "abc", "1.5", "", "99999", "-1", "9" * 19, "9" * 40])
def test_una_referencia_que_no_es_una_inscripcion_se_ignora(
    client: TestClient, pasarela: PasarelaFalsa, referencia: str | None
) -> None:
    pasarela.pago("5001", referencia)
    assert _notificar(client, "5001").status_code == 200
    assert _pagos() == []


@pytest.mark.parametrize(
    ("monto", "moneda"), [(20000, "PEN"), (21001, "PEN"), (21000, "USD"), (210, "PEN")]
)
def test_un_monto_o_moneda_distinto_va_a_devolucion(
    client: TestClient, pasarela: PasarelaFalsa, monto: int, moneda: str
) -> None:
    creada, _ = _inscribir(client)
    pasarela.pago("5001", creada["id"], monto_centimos=monto, moneda=moneda)
    assert _notificar(client, "5001").status_code == 200
    (pago,) = _pagos(creada["id"])
    assert pago["estado"] == "por_devolver"
    assert pago["monto_centimos"] == 21000
    assert pago["monto_confirmado_centimos"] == monto
    assert pago["motivo_devolucion"]
    assert pago["aprobado_en"] is None
    inscripcion = _inscripcion(creada["id"])
    assert inscripcion["estado"] == "pendiente_pago"
    assert inscripcion["codigo_carnet"] is None


def test_un_segundo_pago_aprobado_va_a_devolucion(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    creada, _ = _inscribir(client)
    _aprobada(creada, pasarela, "5001")
    _aprobada(creada, pasarela, "5002")
    _notificar(client, "5001")
    assert _notificar(client, "5002").status_code == 200
    assert _estados(creada["id"]) == ["aprobado", "por_devolver"]
    assert _pagos(creada["id"])[1]["mp_payment_id"] == "5002"
    assert _inscripcion(creada["id"])["estado"] == "pendiente_examen"
    # Y no vuelve a cambiar con otra notificación.
    _notificar(client, "5002")
    assert _estados(creada["id"]) == ["aprobado", "por_devolver"]


def test_un_pago_sobre_una_inscripcion_ya_pagada_a_mano_va_a_devolucion(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    creada, _ = _inscribir(client)
    _, admin = h.usuario(Rol.ADMIN)
    cuerpo = {
        "medio": "yape_directo",
        "numero_operacion": "12345678",
        "fecha_operacion": hoy_en_lima().isoformat(),
        "monto_centimos": 21000,
    }
    manual = client.post(
        f"{URL}/admin/inscripciones/{creada['id']}/pago-manual", json=cuerpo, headers=admin
    )
    assert manual.status_code == 200
    _aprobada(creada, pasarela)
    _notificar(client, "5001")
    assert _estados(creada["id"]) == ["aprobado", "por_devolver"]


def test_un_pago_sobre_una_inscripcion_anulada_va_a_devolucion(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    creada, _ = _inscribir(client)
    _, admin = h.usuario(Rol.ADMIN)
    anulada = client.post(
        f"{URL}/admin/inscripciones/{creada['id']}/anulacion", json={"motivo": "x"}, headers=admin
    )
    assert anulada.status_code == 200
    _aprobada(creada, pasarela)
    assert _notificar(client, "5001").status_code == 200
    (pago,) = _pagos(creada["id"])
    assert pago["estado"] == "por_devolver"
    assert "anulada" in pago["motivo_devolucion"]
    assert _inscripcion(creada["id"])["estado"] == "anulada"


# --- Pago tardío (reserva vencida) --------------------------------------------------------


@pytest.mark.parametrize("marcada", [False, True])
def test_un_pago_tardio_con_cupo_se_aprueba(
    client: TestClient, pasarela: PasarelaFalsa, marcada: bool
) -> None:
    creada, _ = _inscribir(client)
    h.vencer(creada["id"])
    if marcada:
        with SessionLocal() as db:
            db.execute(text("UPDATE inscripciones SET estado = 'vencida'"))
            db.commit()
    _aprobada(creada, pasarela)
    assert _notificar(client, "5001").status_code == 200
    assert _estados(creada["id"]) == ["aprobado"]
    assert _inscripcion(creada["id"])["estado"] == "pendiente_examen"


def test_un_pago_tardio_sin_cupo_va_a_devolucion(
    client: TestClient, pasarela: PasarelaFalsa, periodo: int
) -> None:
    creada, _ = _inscribir(client)
    h.vencer(creada["id"])
    h.llenar(periodo, h.franja_id(), CAPACIDAD, "pendiente_examen")
    _aprobada(creada, pasarela)
    assert _notificar(client, "5001").status_code == 200
    (pago,) = _pagos(creada["id"])
    assert pago["estado"] == "por_devolver"
    assert "cupos" in pago["motivo_devolucion"]
    assert _inscripcion(creada["id"])["estado"] == "pendiente_pago"


def test_un_pago_tardio_cuando_el_alumno_se_volvio_a_inscribir_va_a_devolucion(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    creada, cabecera = _inscribir(client)
    h.vencer(creada["id"])
    nueva = client.post(URL, json=h.cuerpo(), headers=cabecera)  # mismo alumno
    assert nueva.status_code == 201
    _aprobada(creada, pasarela)
    assert _notificar(client, "5001").status_code == 200
    (pago,) = _pagos(creada["id"])
    assert pago["estado"] == "por_devolver"
    assert "otra inscripción" in pago["motivo_devolucion"]
    assert _inscripcion(creada["id"])["estado"] == "vencida"
    assert _inscripcion(nueva.json()["id"])["estado"] == "pendiente_pago"


# --- Fallas -------------------------------------------------------------------------------


def test_si_mercado_pago_falla_se_responde_502_y_no_se_guarda_nada(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    creada, _ = _inscribir(client)
    _aprobada(creada, pasarela)
    pasarela.error = ErrorPasarela()
    respuesta = _notificar(client, "5001")
    assert respuesta.status_code == 502
    assert respuesta.json()["codigo"] == "ERROR_PASARELA"
    # Ni siquiera el evento: Mercado Pago reintenta y se procesa completo.
    assert _eventos() == [] and _pagos() == []
    pasarela.error = None
    assert _notificar(client, "5001").status_code == 200
    assert _estados(creada["id"]) == ["aprobado"]


def test_el_log_no_contiene_secretos_ni_firmas(
    client: TestClient, pasarela: PasarelaFalsa, caplog: pytest.LogCaptureFixture
) -> None:
    creada, _ = _inscribir(client)
    _aprobada(creada, pasarela)
    firma = firmar("5001", "req-1")
    with caplog.at_level(logging.DEBUG):
        _notificar(client, "5001", request_id="req-1", firma=firma)
        _notificar(client, "5001", request_id="req-1", firma="ts=1,v1=" + "0" * 64)
        pasarela.pago("5002", None)
        _notificar(client, "5002")
    hash_firma = firma.split("v1=")[1]
    assert SECRETO not in caplog.text
    assert hash_firma not in caplog.text
    assert "0" * 64 not in caplog.text


# --- Panel admin --------------------------------------------------------------------------


def test_el_admin_ve_los_pagos_por_devolver(client: TestClient, pasarela: PasarelaFalsa) -> None:
    creada, _ = _inscribir(client)
    _aprobada(creada, pasarela, "5001")
    _aprobada(creada, pasarela, "5002")
    _notificar(client, "5001")
    _notificar(client, "5002")
    _, admin = h.usuario(Rol.ADMIN)

    detalle = client.get(f"{URL}/admin/inscripciones/{creada['id']}", headers=admin).json()

    assert detalle["pago"]["mp_payment_id"] == "5001"
    assert detalle["pago"]["estado"] == "aprobado"
    (por_devolver,) = detalle["pagos_por_devolver"]
    assert por_devolver["estado"] == "por_devolver"
    assert por_devolver["mp_payment_id"] == "5002"
    assert por_devolver["monto_confirmado_centimos"] == 21000
    assert por_devolver["motivo_devolucion"]


def test_el_listado_admin_no_hace_consultas_de_mas(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    from sqlalchemy import event

    from app.db.session import engine

    _, admin = h.usuario(Rol.ADMIN)

    def contar() -> int:
        sentencias: list[str] = []

        def registrar(*args: Any) -> None:
            sentencias.append(args[2])

        event.listen(engine, "before_cursor_execute", registrar)
        try:
            assert client.get(f"{URL}/admin/inscripciones", headers=admin).status_code == 200
        finally:
            event.remove(engine, "before_cursor_execute", registrar)
        return len(sentencias)

    for i in range(2):
        creada, _ = _inscribir(client, f"7000000{i}")
        _aprobada(creada, pasarela, f"600{i}")
        _notificar(client, f"600{i}")
        _aprobada(creada, pasarela, f"700{i}")
        _notificar(client, f"700{i}")
    pocas = contar()
    for i in range(2, 6):
        creada, _ = _inscribir(client, f"7000000{i}")
        _aprobada(creada, pasarela, f"600{i}")
        _notificar(client, f"600{i}")
        _aprobada(creada, pasarela, f"700{i}")
        _notificar(client, f"700{i}")
    assert contar() == pocas


# --- Lectura del cuerpo: después de la firma y con tope ------------------------------------


@pytest.fixture
def lecturas(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """Cuenta cuántas veces se lee el flujo del cuerpo de una petición."""
    from starlette.requests import Request

    original = Request.stream
    contador: list[int] = []

    async def espiar(self: Request) -> Any:
        contador.append(1)
        async for trozo in original(self):
            yield trozo

    monkeypatch.setattr(Request, "stream", espiar)
    return contador


def test_sin_firma_o_con_firma_mala_no_se_lee_el_cuerpo(
    client: TestClient, pasarela: PasarelaFalsa, lecturas: list[int]
) -> None:
    sin_firma = client.post(f"{WEBHOOKS}?data.id=5001&type=payment", json=evento("5001"))
    assert sin_firma.status_code == 401
    mala = _notificar(client, "5001", secreto="otro-secreto")
    assert mala.status_code == 401
    assert lecturas == []
    # Con firma buena sí se lee.
    assert _notificar(client, "5001").status_code == 200
    assert lecturas != []


def test_sin_secreto_configurado_tampoco_se_lee_el_cuerpo(
    client: TestClient,
    pasarela: PasarelaFalsa,
    lecturas: list[int],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "mp_webhook_secret", "")
    assert _notificar(client, "5001").status_code == 503
    assert lecturas == []


def test_un_cuerpo_de_mas_de_64_kb_se_trata_como_ilegible(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    creada, _ = _inscribir(client)
    _aprobada(creada, pasarela)
    grande = json.dumps({**evento("5001", evento_id=777), "relleno": "x" * 70_000}).encode()
    assert len(grande) > 64 * 1024
    respuesta = _notificar(client, "5001", bruto=grande, request_id="req-grande")
    # Los parámetros firmados de la consulta mandan: se concilia igual, sin usar el cuerpo.
    assert respuesta.status_code == 200
    assert _estados(creada["id"]) == ["aprobado"]
    assert [e["evento_id"] for e in _eventos()] == ["req-grande"]


def test_un_cuerpo_justo_en_el_tope_se_lee(client: TestClient, pasarela: PasarelaFalsa) -> None:
    creada, _ = _inscribir(client)
    _aprobada(creada, pasarela)
    base = json.dumps({**evento("5001", evento_id=888), "relleno": ""}).encode()
    cuerpo = json.dumps({**evento("5001", evento_id=888), "relleno": "x" * (65_536 - len(base))})
    assert len(cuerpo.encode()) == 65_536
    assert _notificar(client, "5001", bruto=cuerpo.encode()).status_code == 200
    assert [e["evento_id"] for e in _eventos()] == ["888"]


def test_la_lectura_se_detiene_en_el_tope() -> None:
    import asyncio

    from app.modules.inscripciones.webhook_router import TOPE_CUERPO_BYTES, _cuerpo

    leidos: list[int] = []

    class PeticionFalsa:
        headers: dict[str, str] = {}

        async def stream(self) -> Any:
            for i in range(10_000):
                leidos.append(i)
                yield b"x" * 1024

    resultado = asyncio.run(_cuerpo(PeticionFalsa(), None))  # type: ignore[arg-type]
    assert resultado is None
    assert len(leidos) <= TOPE_CUERPO_BYTES // 1024 + 2


def test_un_content_length_enorme_se_trata_como_ilegible_sin_leer() -> None:
    import asyncio

    from app.modules.inscripciones.webhook_router import _cuerpo

    leidos: list[int] = []

    class PeticionFalsa:
        headers = {"content-length": "5000000"}

        async def stream(self) -> Any:
            leidos.append(1)
            yield b"{}"

    assert asyncio.run(_cuerpo(PeticionFalsa(), None)) is None  # type: ignore[arg-type]
    assert leidos == []


def test_una_firma_con_caracteres_no_ascii_es_401(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    respuesta = client.post(
        f"{WEBHOOKS}?data.id=5001&type=payment",
        json=evento("5001"),
        headers={
            "x-request-id": "abc",
            "x-signature": "ts=1765800000,v1=ñandú".encode(),
        },
    )
    assert respuesta.status_code == 401
    assert respuesta.json()["codigo"] == "FIRMA_INVALIDA"


def test_un_json_con_anidamiento_profundo_no_da_500(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    creada, _ = _inscribir(client)
    _aprobada(creada, pasarela)
    bruto = b"[" * 30_000 + b"]" * 30_000  # cabe en 64 KB
    respuesta = _notificar(client, "5001", bruto=bruto)
    assert respuesta.status_code == 200
    assert _estados(creada["id"]) == ["aprobado"]


# --- Pagos revertidos en Mercado Pago (contracargo, reembolso, disputa) ---------------------

CONTRACARGO = pago_service.MOTIVO_CONTRACARGO
REEMBOLSO = pago_service.MOTIVO_REEMBOLSADO
REEMBOLSO_PARCIAL = pago_service.MOTIVO_REEMBOLSO_PARCIAL
EN_DISPUTA = pago_service.MOTIVO_EN_DISPUTA

# (estado de MP, detalle de MP, motivo esperado)
REVERSIONES = [
    ("charged_back", "charged_back", CONTRACARGO),
    ("refunded", "refunded", REEMBOLSO),
    ("approved", "partially_refunded", REEMBOLSO_PARCIAL),
    ("in_mediation", "in_mediation", EN_DISPUTA),
]


def _avisar(
    client: TestClient,
    pasarela: PasarelaFalsa,
    inscripcion_id: int,
    estado: str,
    detalle: str | None = None,
    pago_id: str = "5001",
) -> None:
    pasarela.pago(pago_id, inscripcion_id, estado, detalle=detalle or estado)
    assert _notificar(client, pago_id).status_code == 200


def _motivo(inscripcion_id: int) -> str | None:
    return cast("str | None", _pagos(inscripcion_id)[0]["motivo_devolucion"])


def _aprobada_y_notificada(client: TestClient, pasarela: PasarelaFalsa) -> dict[str, Any]:
    creada, _ = _inscribir(client)
    _aprobada(creada, pasarela)
    assert _notificar(client, "5001").status_code == 200
    return creada


@pytest.mark.parametrize(("estado_mp", "detalle", "motivo"), REVERSIONES)
def test_una_reversion_de_un_pago_aprobado_queda_registrada_sin_tocar_la_inscripcion(
    client: TestClient, pasarela: PasarelaFalsa, estado_mp: str, detalle: str, motivo: str
) -> None:
    creada = _aprobada_y_notificada(client, pasarela)
    antes_pago = _pagos(creada["id"])[0]
    antes_inscripcion = _inscripcion(creada["id"])

    _avisar(client, pasarela, creada["id"], estado_mp, detalle)

    (pago,) = _pagos(creada["id"])
    assert pago["estado"] == "aprobado"
    assert pago["motivo_devolucion"] == motivo
    assert pago["mp_status_detail"] == detalle
    assert pago["aprobado_en"] == antes_pago["aprobado_en"]
    assert pago["monto_confirmado_centimos"] == antes_pago["monto_confirmado_centimos"]
    assert _inscripcion(creada["id"]) == antes_inscripcion  # estado, cupo y carnet intactos


@pytest.mark.parametrize(("estado_mp", "detalle", "motivo"), REVERSIONES)
def test_repetir_la_reversion_no_cambia_nada(
    client: TestClient, pasarela: PasarelaFalsa, estado_mp: str, detalle: str, motivo: str
) -> None:
    creada = _aprobada_y_notificada(client, pasarela)
    _avisar(client, pasarela, creada["id"], estado_mp, detalle)
    una_vez = _pagos(creada["id"])
    _avisar(client, pasarela, creada["id"], estado_mp, detalle)
    assert _pagos(creada["id"]) == una_vez


def test_los_motivos_de_reversion_son_claros_y_caben_en_la_columna() -> None:
    assert CONTRACARGO == (
        "Contracargo: el titular desconoció el pago y Mercado Pago retiró el dinero."
    )
    for motivo in (CONTRACARGO, REEMBOLSO, REEMBOLSO_PARCIAL, EN_DISPUTA):
        assert 0 < len(motivo) <= 200
    assert len({CONTRACARGO, REEMBOLSO, REEMBOLSO_PARCIAL, EN_DISPUTA}) == 4


@pytest.mark.parametrize(
    "firme",
    [
        ("charged_back", "charged_back", CONTRACARGO),
        ("refunded", "refunded", REEMBOLSO),
        ("approved", "partially_refunded", REEMBOLSO_PARCIAL),
    ],
)
def test_una_disputa_tardia_no_reemplaza_un_contracargo_ni_un_reembolso(
    client: TestClient, pasarela: PasarelaFalsa, firme: tuple[str, str, str]
) -> None:
    estado_mp, detalle, motivo = firme
    creada = _aprobada_y_notificada(client, pasarela)
    _avisar(client, pasarela, creada["id"], estado_mp, detalle)
    _avisar(client, pasarela, creada["id"], "in_mediation")
    assert _motivo(creada["id"]) == motivo
    assert _pagos(creada["id"])[0]["mp_status_detail"] == detalle


def test_un_contracargo_reemplaza_a_la_disputa_y_un_reembolso_total_al_parcial(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    creada = _aprobada_y_notificada(client, pasarela)
    _avisar(client, pasarela, creada["id"], "in_mediation")
    assert _motivo(creada["id"]) == EN_DISPUTA
    _avisar(client, pasarela, creada["id"], "approved", "partially_refunded")
    assert _motivo(creada["id"]) == REEMBOLSO_PARCIAL
    _avisar(client, pasarela, creada["id"], "refunded")
    assert _motivo(creada["id"]) == REEMBOLSO
    # Un parcial atrasado no rebaja un reembolso total.
    _avisar(client, pasarela, creada["id"], "approved", "partially_refunded")
    assert _motivo(creada["id"]) == REEMBOLSO
    _avisar(client, pasarela, creada["id"], "charged_back")
    assert _motivo(creada["id"]) == CONTRACARGO
    _avisar(client, pasarela, creada["id"], "refunded")
    assert _motivo(creada["id"]) == CONTRACARGO


def test_un_aprobado_normal_solo_limpia_la_disputa(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    creada = _aprobada_y_notificada(client, pasarela)
    _avisar(client, pasarela, creada["id"], "in_mediation")
    assert _motivo(creada["id"]) == EN_DISPUTA
    _avisar(client, pasarela, creada["id"], "approved", "accredited")
    assert _motivo(creada["id"]) is None
    assert _pagos(creada["id"])[0]["mp_status_detail"] == "accredited"
    assert _estados(creada["id"]) == ["aprobado"]


@pytest.mark.parametrize(("estado_mp", "detalle", "motivo"), REVERSIONES[:3])
def test_un_aprobado_normal_no_borra_un_contracargo_ni_un_reembolso(
    client: TestClient, pasarela: PasarelaFalsa, estado_mp: str, detalle: str, motivo: str
) -> None:
    creada = _aprobada_y_notificada(client, pasarela)
    _avisar(client, pasarela, creada["id"], estado_mp, detalle)
    _avisar(client, pasarela, creada["id"], "approved", "accredited")
    assert _motivo(creada["id"]) == motivo
    assert _pagos(creada["id"])[0]["mp_status_detail"] == detalle


def test_un_aprobado_normal_repetido_no_deja_motivo(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    creada = _aprobada_y_notificada(client, pasarela)
    _avisar(client, pasarela, creada["id"], "approved", "accredited")
    assert _motivo(creada["id"]) is None


@pytest.mark.parametrize(
    ("estado_mp", "detalle", "marca"),
    [
        ("refunded", "refunded", "ya devolvió el dinero"),
        ("charged_back", "charged_back", "ya retiró el dinero"),
    ],
)
def test_un_pago_por_devolver_revertido_avisa_que_el_dinero_ya_volvio(
    client: TestClient, pasarela: PasarelaFalsa, estado_mp: str, detalle: str, marca: str
) -> None:
    creada, _ = _inscribir(client)
    _aprobada(creada, pasarela, "5001")
    _aprobada(creada, pasarela, "5002")
    _notificar(client, "5001")
    _notificar(client, "5002")  # segundo aprobado: por_devolver
    original = _pagos(creada["id"])[1]
    assert original["estado"] == "por_devolver"

    _avisar(client, pasarela, creada["id"], estado_mp, detalle, pago_id="5002")
    _avisar(client, pasarela, creada["id"], estado_mp, detalle, pago_id="5002")  # repetido

    pago = _pagos(creada["id"])[1]
    assert pago["estado"] == "por_devolver"
    assert marca in pago["motivo_devolucion"]
    assert original["motivo_devolucion"] in pago["motivo_devolucion"]
    assert len(pago["motivo_devolucion"]) <= 200
    assert pago["monto_confirmado_centimos"] == original["monto_confirmado_centimos"]
    assert pago["aprobado_en"] is None
    assert _pagos(creada["id"])[0]["estado"] == "aprobado"  # el primero, intacto


def test_un_por_devolver_con_motivo_largo_no_pasa_de_200_caracteres(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    creada, _ = _inscribir(client)
    _aprobada(creada, pasarela)
    _notificar(client, "5001")
    with SessionLocal() as db:
        db.execute(
            text("UPDATE pagos SET estado = 'por_devolver', motivo_devolucion = :m"),
            {"m": "x" * 200},
        )
        db.commit()
    _avisar(client, pasarela, creada["id"], "refunded")
    _avisar(client, pasarela, creada["id"], "charged_back")
    motivo = _motivo(creada["id"])
    assert motivo is not None and len(motivo) <= 200
    assert "ya devolvió el dinero" in motivo


def test_un_por_devolver_ignora_la_disputa(client: TestClient, pasarela: PasarelaFalsa) -> None:
    creada, _ = _inscribir(client)
    _aprobada(creada, pasarela, "5001")
    _aprobada(creada, pasarela, "5002")
    _notificar(client, "5001")
    _notificar(client, "5002")
    antes = _pagos(creada["id"])
    _avisar(client, pasarela, creada["id"], "in_mediation", pago_id="5002")
    assert _pagos(creada["id"]) == antes


@pytest.mark.parametrize("estado_mp", ["refunded", "charged_back"])
def test_una_reversion_sin_pago_guardado_se_ignora(
    client: TestClient, pasarela: PasarelaFalsa, estado_mp: str
) -> None:
    creada, _ = _inscribir(client)
    _avisar(client, pasarela, creada["id"], estado_mp)
    assert _pagos(creada["id"]) == []


@pytest.mark.parametrize("estado_mp", ["refunded", "charged_back"])
def test_una_reversion_de_un_pago_rechazado_no_cambia_nada(
    client: TestClient, pasarela: PasarelaFalsa, estado_mp: str
) -> None:
    creada, _ = _inscribir(client)
    _avisar(client, pasarela, creada["id"], "rejected")
    antes = _pagos(creada["id"])
    _avisar(client, pasarela, creada["id"], estado_mp)
    assert _pagos(creada["id"]) == antes


@pytest.mark.parametrize(("estado_mp", "detalle", "motivo"), REVERSIONES)
def test_el_admin_ve_el_pago_aprobado_revertido(
    client: TestClient, pasarela: PasarelaFalsa, estado_mp: str, detalle: str, motivo: str
) -> None:
    creada = _aprobada_y_notificada(client, pasarela)
    _, admin = h.usuario(Rol.ADMIN)
    normal = client.get(f"{URL}/admin/inscripciones/{creada['id']}", headers=admin).json()
    assert normal["pagos_por_devolver"] == []  # un aprobado normal no se lista

    _avisar(client, pasarela, creada["id"], estado_mp, detalle)

    detalle_admin = client.get(f"{URL}/admin/inscripciones/{creada['id']}", headers=admin).json()
    (revisar,) = detalle_admin["pagos_por_devolver"]
    assert revisar["estado"] == "aprobado"
    assert revisar["motivo_devolucion"] == motivo
    assert revisar["mp_payment_id"] == "5001"
    assert detalle_admin["estado"] == "pendiente_examen"
    listado = client.get(f"{URL}/admin/inscripciones", headers=admin).json()
    (item,) = listado["items"]
    assert len(item["pagos_por_devolver"]) == 1


def test_el_admin_deja_de_ver_una_disputa_resuelta(
    client: TestClient, pasarela: PasarelaFalsa
) -> None:
    creada = _aprobada_y_notificada(client, pasarela)
    _, admin = h.usuario(Rol.ADMIN)
    _avisar(client, pasarela, creada["id"], "in_mediation")
    _avisar(client, pasarela, creada["id"], "approved", "accredited")
    detalle = client.get(f"{URL}/admin/inscripciones/{creada['id']}", headers=admin).json()
    assert detalle["pagos_por_devolver"] == []
