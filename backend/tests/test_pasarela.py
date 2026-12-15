"""Adaptador de Mercado Pago (VG-9): se simula solo la capa HTTP del SDK, nunca la red."""

import json
from datetime import UTC, datetime
from typing import Any

import pytest
import requests
from mercadopago.http import HttpClient

from app.core.errors import ErrorPasarela
from app.modules.inscripciones.models.enums import MedioPago
from app.modules.inscripciones.pasarela import (
    MercadoPago,
    PagoPasarela,
    SolicitudPreferencia,
)

TOKEN = "TEST-token-secreto"


class HttpFalso(HttpClient):
    """Reemplaza la red: guarda las llamadas y devuelve respuestas preparadas."""

    def __init__(self, respuesta: dict[str, Any] | Exception) -> None:
        self.respuesta = respuesta
        self.llamadas: list[dict[str, Any]] = []

    def request(self, method: str, url: str, **kwargs: Any) -> dict[str, Any]:  # type: ignore[override]
        self.llamadas.append({"method": method, "url": url, **kwargs})
        if isinstance(self.respuesta, Exception):
            raise self.respuesta
        return self.respuesta


def _adaptador(respuesta: dict[str, Any] | Exception) -> tuple[MercadoPago, HttpFalso]:
    http = HttpFalso(respuesta)
    return MercadoPago(TOKEN, http_client=http), http


def _solicitud(url_publica: str = "https://talentosaqp.pe") -> SolicitudPreferencia:
    return SolicitudPreferencia(
        inscripcion_id=123,
        titulo="Matrícula 2027 INS-0123",
        monto_centimos=21000,
        url_publica=url_publica,
        expira_en=datetime(2026, 12, 15, 15, 0, 5, 123000, tzinfo=UTC),
    )


def _cuerpo(http: HttpFalso) -> dict[str, Any]:
    return dict(json.loads(http.llamadas[0]["data"]))


# --- Preferencia --------------------------------------------------------------------------


def test_la_preferencia_se_arma_con_el_total_y_las_urls_del_sitio() -> None:
    adaptador, http = _adaptador(
        {"status": 201, "response": {"init_point": "https://mp/pagar", "sandbox_init_point": "x"}}
    )
    assert adaptador.crear_preferencia(_solicitud()) == "https://mp/pagar"

    llamada = http.llamadas[0]
    assert llamada["method"] == "POST"
    assert llamada["url"].endswith("/checkout/preferences")
    assert llamada["timeout"] == 10.0
    cuerpo = _cuerpo(http)
    assert cuerpo["items"] == [
        {
            "title": "Matrícula 2027 INS-0123",
            "quantity": 1,
            "currency_id": "PEN",
            "unit_price": 210.0,
        }
    ]
    assert cuerpo["external_reference"] == "123"
    assert cuerpo["back_urls"] == {
        "success": "https://talentosaqp.pe/pago/exito",
        "pending": "https://talentosaqp.pe/pago/pendiente",
        "failure": "https://talentosaqp.pe/pago/error",
    }
    assert cuerpo["auto_return"] == "approved"
    assert cuerpo["expires"] is True
    # Hora de Lima (-05:00) con milisegundos.
    assert cuerpo["expiration_date_to"] == "2026-12-15T10:00:05.123-05:00"
    assert cuerpo["payment_methods"] == {
        "excluded_payment_types": [{"id": "ticket"}, {"id": "atm"}]
    }
    # Sin datos del pagador. La URL de notificación lleva el origen del webhook.
    assert "payer" not in cuerpo
    assert (
        cuerpo["notification_url"]
        == "https://talentosaqp.pe/api/v1/webhooks/mercadopago?source_news=webhooks"
    )


def test_sin_https_no_se_pide_auto_return() -> None:
    adaptador, http = _adaptador({"status": 201, "response": {"init_point": "https://mp/p"}})
    adaptador.crear_preferencia(_solicitud("http://localhost:5173"))
    cuerpo = _cuerpo(http)
    assert "auto_return" not in cuerpo
    assert "notification_url" not in cuerpo  # Mercado Pago rechaza URLs no públicas
    assert cuerpo["back_urls"]["success"] == "http://localhost:5173/pago/exito"


def test_el_monto_no_pasa_por_float_con_error() -> None:
    adaptador, http = _adaptador({"status": 201, "response": {"init_point": "https://mp/p"}})
    solicitud = SolicitudPreferencia(
        inscripcion_id=1,
        titulo="t",
        monto_centimos=1999,
        url_publica="https://a.pe",
        expira_en=datetime(2026, 12, 15, tzinfo=UTC),
    )
    adaptador.crear_preferencia(solicitud)
    assert _cuerpo(http)["items"][0]["unit_price"] == 19.99


@pytest.mark.parametrize(
    "respuesta",
    [
        {"status": 400, "response": {"message": "x"}},
        {"status": 401, "response": None},
        {"status": 500, "response": None},
        {"status": 201, "response": None},
        {"status": 201, "response": {}},
        {"status": 201, "response": {"init_point": ""}},
        {"status": 201, "response": {"init_point": 5}},
        {"status": 201, "response": {"init_point": "http://inseguro"}},
        {"status": 201, "response": []},
        requests.ConnectionError("sin red"),
        requests.Timeout("lento"),
    ],
)
def test_una_preferencia_con_falla_es_error_de_pasarela(
    respuesta: dict[str, Any] | Exception,
) -> None:
    adaptador, _ = _adaptador(respuesta)
    with pytest.raises(ErrorPasarela):
        adaptador.crear_preferencia(_solicitud())


# --- Consulta de pagos --------------------------------------------------------------------


def _pago_mp(**cambios: Any) -> dict[str, Any]:
    pago: dict[str, Any] = {
        "id": 987654321,
        "status": "approved",
        "status_detail": "accredited",
        "transaction_amount": 210,
        "currency_id": "PEN",
        "external_reference": "123",
        "payment_method_id": "visa",
        "payer": {"email": "no-debe-salir@ejemplo.pe", "identification": {"number": "1"}},
    }
    pago.update(cambios)
    return {"status": 200, "response": pago}


def test_se_lee_el_pago_con_tarjeta() -> None:
    adaptador, http = _adaptador(_pago_mp())
    assert adaptador.consultar_pago("987654321") == PagoPasarela(
        id="987654321",
        estado="approved",
        detalle="accredited",
        monto_centimos=21000,
        moneda="PEN",
        referencia="123",
        medio=MedioPago.TARJETA_PASARELA,
    )
    assert http.llamadas[0]["method"] == "GET"
    assert http.llamadas[0]["url"].endswith("/v1/payments/987654321")
    assert http.llamadas[0]["timeout"] == 10.0


def test_yape_se_distingue_de_la_tarjeta() -> None:
    adaptador, _ = _adaptador(_pago_mp(payment_method_id="yape"))
    pago = adaptador.consultar_pago("1")
    assert pago is not None
    assert pago.medio is MedioPago.YAPE_PASARELA


@pytest.mark.parametrize(
    ("monto", "centimos"),
    [(210, 21000), (210.0, 21000), ("210.00", 21000), (0.29, 29), (19.99, 1999), ("1e2", 10000)],
)
def test_el_monto_se_convierte_a_centimos_exactos(monto: Any, centimos: int) -> None:
    adaptador, _ = _adaptador(_pago_mp(transaction_amount=monto))
    pago = adaptador.consultar_pago("1")
    assert pago is not None
    assert pago.monto_centimos == centimos


def test_un_pago_inexistente_devuelve_none() -> None:
    adaptador, _ = _adaptador({"status": 404, "response": {"message": "Payment not found"}})
    assert adaptador.consultar_pago("1") is None


def test_sin_referencia_ni_detalle() -> None:
    adaptador, _ = _adaptador(_pago_mp(external_reference=None, status_detail=None))
    pago = adaptador.consultar_pago("1")
    assert pago is not None
    assert pago.referencia is None
    assert pago.detalle is None


@pytest.mark.parametrize(
    "respuesta",
    [
        {"status": 401, "response": {"message": "invalid token"}},
        {"status": 500, "response": None},
        {"status": 200, "response": None},
        {"status": 200, "response": []},
        _pago_mp(id=None),
        _pago_mp(status=None),
        _pago_mp(transaction_amount=None),
        _pago_mp(transaction_amount="abc"),
        _pago_mp(transaction_amount=210.005),
        _pago_mp(transaction_amount=float("nan")),
        _pago_mp(currency_id=None),
        requests.ConnectionError("sin red"),
        requests.Timeout("lento"),
    ],
)
def test_otras_fallas_son_error_de_pasarela(respuesta: dict[str, Any] | Exception) -> None:
    adaptador, _ = _adaptador(respuesta)
    with pytest.raises(ErrorPasarela):
        adaptador.consultar_pago("1")


def test_el_token_no_se_filtra_en_el_error() -> None:
    adaptador, _ = _adaptador(requests.ConnectionError(f"fallo con {TOKEN}"))
    with pytest.raises(ErrorPasarela) as error:
        adaptador.consultar_pago("1")
    assert TOKEN not in str(error.value)
    assert TOKEN not in error.value.mensaje


# --- Búsqueda de pagos por referencia -----------------------------------------------------


def _busqueda(*resultados: dict[str, Any]) -> dict[str, Any]:
    return {"status": 200, "response": {"results": list(resultados)}}


def test_se_buscan_los_pagos_por_referencia() -> None:
    yape = _pago_mp(id=2, payment_method_id="yape", status="pending")["response"]
    tarjeta = _pago_mp(id=1)["response"]
    adaptador, http = _adaptador(_busqueda(yape, tarjeta))

    pagos = adaptador.buscar_pagos("123")

    assert [(p.id, p.estado, p.medio) for p in pagos] == [
        ("2", "pending", MedioPago.YAPE_PASARELA),
        ("1", "approved", MedioPago.TARJETA_PASARELA),
    ]
    llamada = http.llamadas[0]
    assert llamada["method"] == "GET"
    assert "/v1/payments/search" in llamada["url"]
    assert llamada["timeout"] == 10.0
    assert llamada["params"]["external_reference"] == "123"
    assert llamada["params"]["limit"] == 30


def test_la_busqueda_omite_los_pagos_de_otra_referencia() -> None:
    ajeno = _pago_mp(id=9, external_reference="999")["response"]
    propio = _pago_mp(id=1)["response"]
    adaptador, _ = _adaptador(_busqueda(ajeno, propio, "basura"))  # type: ignore[arg-type]
    assert [p.id for p in adaptador.buscar_pagos("123")] == ["1"]


def test_una_busqueda_sin_resultados_es_una_lista_vacia() -> None:
    adaptador, _ = _adaptador(_busqueda())
    assert adaptador.buscar_pagos("123") == []


@pytest.mark.parametrize(
    "respuesta",
    [
        {"status": 401, "response": {"message": "invalid token"}},
        {"status": 500, "response": None},
        {"status": 200, "response": None},
        {"status": 200, "response": {"results": None}},
        {"status": 200, "response": {}},
        _busqueda(_pago_mp(id=None)["response"]),
        requests.ConnectionError("sin red"),
    ],
)
def test_una_busqueda_con_falla_es_error_de_pasarela(
    respuesta: dict[str, Any] | Exception,
) -> None:
    adaptador, _ = _adaptador(respuesta)
    with pytest.raises(ErrorPasarela):
        adaptador.buscar_pagos("123")
