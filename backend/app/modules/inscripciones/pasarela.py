"""Pasarela de pagos (VG-9): puerto y adaptador de Mercado Pago (Checkout Pro).

``PasarelaPagos`` es el puerto que usa el servicio; ``MercadoPago`` es el adaptador con el
SDK oficial. En las pruebas se reemplaza el puerto con ``app.dependency_overrides``.
Nunca se registran ni se devuelven datos del pagador, el token ni el contenido crudo.
"""

import logging
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Protocol
from zoneinfo import ZoneInfo

import mercadopago
from mercadopago.config import RequestOptions

from app.core.config import get_settings
from app.core.errors import ErrorPasarela, PagoNoDisponible
from app.modules.inscripciones.models.enums import MedioPago

logger = logging.getLogger(__name__)

ZONA_LIMA = ZoneInfo("America/Lima")
TIMEOUT_SEGUNDOS = 10.0
MONEDA = "PEN"
# El efectivo en agentes y cajeros sobrevive a la reserva de 30 minutos: no se ofrece.
TIPOS_EXCLUIDOS = ("ticket", "atm")


@dataclass(frozen=True)
class SolicitudPreferencia:
    inscripcion_id: int
    titulo: str  # sin el nombre ni el DNI del menor
    monto_centimos: int
    url_publica: str
    expira_en: datetime


@dataclass(frozen=True)
class PagoPasarela:
    id: str
    estado: str  # el ``status`` de Mercado Pago, tal cual
    detalle: str | None
    monto_centimos: int
    moneda: str
    referencia: str | None  # external_reference: el id de la inscripción
    medio: MedioPago


class PasarelaPagos(Protocol):
    def crear_preferencia(self, solicitud: SolicitudPreferencia) -> str:
        """Devuelve el ``init_point``: la URL de pago de Mercado Pago."""
        ...

    def consultar_pago(self, pago_id: str) -> PagoPasarela | None:
        """El pago según Mercado Pago, o None si no existe."""
        ...

    def buscar_pagos(self, referencia: str) -> list[PagoPasarela]:
        """Los pagos de Mercado Pago cuyo ``external_reference`` es ``referencia``."""
        ...


def _centimos(valor: Any) -> int:
    """Soles de Mercado Pago (número o texto) a céntimos, sin aritmética de float."""
    try:
        soles = Decimal(str(valor))
        centimos = soles * 100
        if not soles.is_finite() or centimos != centimos.to_integral_value():
            raise ValueError("monto con fracciones de céntimo")
        return int(centimos)
    except (InvalidOperation, ValueError, TypeError) as error:
        raise ErrorPasarela() from error


def _texto(valor: Any) -> str | None:
    return None if valor is None else str(valor)


class MercadoPago:
    """Adaptador del SDK oficial. ``http_client`` solo se pasa en las pruebas."""

    def __init__(self, access_token: str, http_client: Any = None) -> None:
        self._sdk = mercadopago.SDK(
            access_token,
            http_client=http_client,
            request_options=RequestOptions(connection_timeout=TIMEOUT_SEGUNDOS, max_retries=1),
        )

    def crear_preferencia(self, solicitud: SolicitudPreferencia) -> str:
        url = solicitud.url_publica.rstrip("/")
        cuerpo: dict[str, Any] = {
            "items": [
                {
                    "title": solicitud.titulo,
                    "quantity": 1,
                    "currency_id": MONEDA,
                    "unit_price": float(Decimal(solicitud.monto_centimos) / 100),
                }
            ],
            "external_reference": str(solicitud.inscripcion_id),
            "back_urls": {
                "success": f"{url}/pago/exito",
                "pending": f"{url}/pago/pendiente",
                "failure": f"{url}/pago/error",
            },
            "expires": True,
            "expiration_date_to": solicitud.expira_en.astimezone(ZONA_LIMA).isoformat(
                timespec="milliseconds"
            ),
            "payment_methods": {"excluded_payment_types": [{"id": t} for t in TIPOS_EXCLUIDOS]},
        }
        # Mercado Pago rechaza auto_return si las back_urls no son https.
        # Lo mismo con notification_url: debe ser una URL pública.
        if url.startswith("https://"):
            cuerpo["auto_return"] = "approved"
            cuerpo["notification_url"] = f"{url}/api/v1/webhooks/mercadopago?source_news=webhooks"
        respuesta = self._llamar(lambda: self._sdk.preference().create(cuerpo))
        datos = respuesta.get("response")
        init_point = datos.get("init_point") if isinstance(datos, dict) else None
        if (
            respuesta.get("status") not in (200, 201)
            or not isinstance(init_point, str)
            or not init_point.startswith("https://")
        ):
            logger.warning("Mercado Pago no creó la preferencia: HTTP %s", respuesta.get("status"))
            raise ErrorPasarela()
        return init_point

    def consultar_pago(self, pago_id: str) -> PagoPasarela | None:
        respuesta = self._llamar(lambda: self._sdk.payment().get(pago_id))
        estado_http = respuesta.get("status")
        if estado_http == 404:
            return None
        datos = respuesta.get("response")
        if estado_http != 200 or not isinstance(datos, dict):
            logger.warning("Mercado Pago no devolvió el pago: HTTP %s", estado_http)
            raise ErrorPasarela()
        return self._a_pago(datos)

    def buscar_pagos(self, referencia: str) -> list[PagoPasarela]:
        filtros = {
            "external_reference": referencia,
            "sort": "date_created",
            "criteria": "desc",
            "limit": 30,
        }
        respuesta = self._llamar(lambda: self._sdk.payment().search(filtros))
        datos = respuesta.get("response")
        resultados = datos.get("results") if isinstance(datos, dict) else None
        if respuesta.get("status") != 200 or not isinstance(resultados, list):
            logger.warning("Mercado Pago no devolvió la búsqueda: HTTP %s", respuesta.get("status"))
            raise ErrorPasarela()
        pagos: list[PagoPasarela] = []
        for resultado in resultados:
            if not isinstance(resultado, dict) or (
                _texto(resultado.get("external_reference")) != referencia
            ):
                continue
            pagos.append(self._a_pago(resultado))
        return pagos

    @staticmethod
    def _a_pago(datos: dict[str, Any]) -> PagoPasarela:
        if datos.get("id") is None or not datos.get("status") or not datos.get("currency_id"):
            raise ErrorPasarela()
        return PagoPasarela(
            id=str(datos["id"]),
            estado=str(datos["status"]),
            detalle=_texto(datos.get("status_detail")),
            monto_centimos=_centimos(datos.get("transaction_amount")),
            moneda=str(datos["currency_id"]),
            referencia=_texto(datos.get("external_reference")),
            medio=(
                MedioPago.YAPE_PASARELA
                if datos.get("payment_method_id") == "yape"
                else MedioPago.TARJETA_PASARELA
            ),
        )

    @staticmethod
    def _llamar(accion: Any) -> dict[str, Any]:
        """Toda falla de red o del SDK es ``ErrorPasarela``; no se registra el mensaje."""
        try:
            respuesta = accion()
        except Exception as error:
            logger.warning("Falla al llamar a Mercado Pago: %s", type(error).__name__)
            raise ErrorPasarela() from error
        if not isinstance(respuesta, dict):
            raise ErrorPasarela()
        return respuesta


def pago_en_linea_disponible() -> bool:
    """Hay pago en línea solo con el token y el secreto del webhook: con uno solo se cobraría
    sin poder confirmar la inscripción (o se confirmaría sin cobrar)."""
    ajustes = get_settings()
    return bool(ajustes.mp_access_token and ajustes.mp_webhook_secret)


def obtener_pasarela() -> PasarelaPagos:
    """Dependencia de FastAPI. Sin ``MP_ACCESS_TOKEN`` el pago en línea no está disponible."""
    token = get_settings().mp_access_token
    if not token:
        raise PagoNoDisponible()
    return MercadoPago(token)
