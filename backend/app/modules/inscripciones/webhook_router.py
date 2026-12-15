"""Webhook público de Mercado Pago (VG-9). La autenticidad se prueba con la firma, no con JWT."""

import json
import logging
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Query, Request

from app.db.session import DbSession, RutaTransaccional
from app.modules.inscripciones import pago_service
from app.modules.inscripciones.pasarela import PasarelaPagos, obtener_pasarela

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/webhooks", tags=["webhooks"], route_class=RutaTransaccional)


TOPE_CUERPO_BYTES = 64 * 1024  # una notificación real pesa menos de 1 KB


def _firma_verificada(
    x_signature: Annotated[str | None, Header()] = None,
    x_request_id: Annotated[str | None, Header()] = None,
    data_id: Annotated[str | None, Query(alias="data.id")] = None,
) -> None:
    """Primero la firma: no depende del cuerpo, así que sin ella el cuerpo no se lee."""
    pago_service.verificar_firma(x_signature, x_request_id, data_id)


async def _cuerpo(request: Request, _firma: Annotated[None, Depends(_firma_verificada)]) -> Any:
    """El cuerpo JSON, o None si falta, pesa más del tope o no es JSON: nunca un 500.

    Solo se lee con la firma verificada y se corta al llegar al tope. Un cuerpo ilegible no
    detiene el proceso: los parámetros firmados de la consulta bastan para conciliar.
    """
    declarado = request.headers.get("content-length", "")
    if declarado.isascii() and declarado.isdecimal() and int(declarado) > TOPE_CUERPO_BYTES:
        return None
    partes: list[bytes] = []
    leidos = 0
    async for parte in request.stream():
        leidos += len(parte)
        if leidos > TOPE_CUERPO_BYTES:
            return None
        partes.append(parte)
    try:
        return json.loads(b"".join(partes))
    except (ValueError, RecursionError):  # JSON inválido o anidado a una profundidad absurda
        return None


@router.post("/mercadopago")
def mercadopago(
    db: DbSession,
    pasarela: Annotated[PasarelaPagos, Depends(obtener_pasarela)],
    cuerpo: Annotated[Any, Depends(_cuerpo)],
    x_request_id: Annotated[str | None, Header()] = None,
    data_id: Annotated[str | None, Query(alias="data.id")] = None,
    tipo: Annotated[str | None, Query(alias="type")] = None,
    topic: Annotated[str | None, Query()] = None,
) -> dict[str, str]:
    """Notificación de pago. La firma ya se verificó al leer el cuerpo (``_cuerpo``).

    El id del pago sale de la consulta firmada, no del cuerpo.
    """
    if (
        data_id is None
        or not pago_service.PATRON_ID_PAGO.match(data_id)
        or not pago_service.es_notificacion_de_pago(cuerpo, tipo or topic)
    ):
        return {"estado": "ignorado"}
    evento = pago_service.evento_de(cuerpo, data_id, x_request_id)
    pago_service.procesar_pago(db, pasarela, data_id, evento)
    return {"estado": "procesado"}
