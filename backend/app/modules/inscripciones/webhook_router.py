"""Webhook público de Mercado Pago (VG-9). La autenticidad se prueba con la firma, no con JWT."""

import json
import logging
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Query, Request

from app.db.session import DbSession
from app.modules.inscripciones import pago_service
from app.modules.inscripciones.pasarela import PasarelaPagos, obtener_pasarela

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


async def _cuerpo(request: Request) -> Any:
    """El cuerpo JSON, o None si falta o no es JSON: nunca debe dar un 500."""
    try:
        return json.loads(await request.body())
    except ValueError:
        return None


@router.post("/mercadopago")
def mercadopago(
    db: DbSession,
    pasarela: Annotated[PasarelaPagos, Depends(obtener_pasarela)],
    cuerpo: Annotated[Any, Depends(_cuerpo)],
    x_signature: Annotated[str | None, Header()] = None,
    x_request_id: Annotated[str | None, Header()] = None,
    data_id: Annotated[str | None, Query(alias="data.id")] = None,
    tipo: Annotated[str | None, Query(alias="type")] = None,
    topic: Annotated[str | None, Query()] = None,
) -> dict[str, str]:
    """Notificación de pago. Primero la firma; el id del pago sale de la consulta firmada."""
    pago_service.verificar_firma(x_signature, x_request_id, data_id)
    if (
        data_id is None
        or not pago_service.PATRON_ID_PAGO.match(data_id)
        or not pago_service.es_notificacion_de_pago(cuerpo, tipo or topic)
    ):
        return {"estado": "ignorado"}
    evento = pago_service.evento_de(cuerpo, data_id, x_request_id)
    pago_service.procesar_pago(db, pasarela, data_id, evento)
    return {"estado": "procesado"}
