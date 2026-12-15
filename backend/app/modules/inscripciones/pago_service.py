"""Pagos con Mercado Pago Checkout Pro (VG-9): crear la preferencia y conciliar el webhook.

Diseño de la solución §6; diseño de datos §4.3 (pago tardío) y §4.4 (orden de bloqueo).
"""

import logging
import re
import secrets
import uuid
from dataclasses import dataclass
from typing import Any

from mercadopago.webhook import InvalidWebhookSignatureError, WebhookSignatureValidator
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import EstadoNoPermite, FirmaInvalida, PagoNoDisponible, ReservaVencida
from app.modules.inscripciones import repository, service
from app.modules.inscripciones.models import Inscripcion, Pago
from app.modules.inscripciones.models.enums import EstadoInscripcion, EstadoPago
from app.modules.inscripciones.pasarela import (
    MONEDA,
    PagoPasarela,
    PasarelaPagos,
    SolicitudPreferencia,
)

logger = logging.getLogger(__name__)


def crear_preferencia(
    db: Session, apoderado_id: int, inscripcion_id: int, pasarela: PasarelaPagos
) -> str:
    """URL de pago de Checkout Pro para una inscripción con la reserva vigente.

    No crea ninguna fila en ``pagos``: el medio (Yape o tarjeta) se conoce con el webhook.
    """
    inscripcion = service.obtener_inscripcion(db, apoderado_id, inscripcion_id)
    if inscripcion.estado is EstadoInscripcion.VENCIDA:
        raise ReservaVencida()
    if inscripcion.estado is not EstadoInscripcion.PENDIENTE_PAGO:
        raise EstadoNoPermite("La inscripción ya está pagada o anulada.")
    return pasarela.crear_preferencia(
        SolicitudPreferencia(
            inscripcion_id=inscripcion.id,
            # Sin el nombre ni el DNI del menor: es lo que ve Mercado Pago.
            titulo=f"Matrícula {inscripcion.periodo} {inscripcion.codigo}",
            monto_centimos=inscripcion.monto_total_centimos,
            url_publica=get_settings().url_publica,
            expira_en=inscripcion.reserva_expira_en,
        )
    )


# --- Webhook: firma -----------------------------------------------------------------------

PATRON_ID_PAGO = re.compile(r"^[0-9]{1,30}$")  # ids de pago de Mercado Pago: solo dígitos
LARGO_EVENTO_ID = 60  # webhook_eventos.evento_id
LARGO_MAX_REFERENCIA = 18  # dígitos que caben en un BIGINT


def verificar_firma(x_signature: str | None, x_request_id: str | None, data_id: str | None) -> None:
    """Valida ``x-signature`` con el SDK. Debe ser lo primero que se hace con el webhook.

    Sin secreto configurado no se acepta nada. Sin tolerancia de tiempo: la documentación
    de Mercado Pago no es consistente sobre las unidades de ``ts``. Nunca se registra la
    firma ni el secreto.
    """
    secreto = get_settings().mp_webhook_secret
    if not secreto:
        raise PagoNoDisponible()
    try:
        WebhookSignatureValidator.validate(x_signature, x_request_id, data_id, secreto)
    except InvalidWebhookSignatureError as error:
        logger.warning("Webhook de Mercado Pago con firma inválida: %s", error.reason.value)
        raise FirmaInvalida() from error


# --- Webhook: conciliación ----------------------------------------------------------------

# Estados de Mercado Pago que se traducen a un estado de pago propio. Los demás (refunded,
# charged_back y los desconocidos) no cambian nada: las devoluciones son VG-28.
_APROBADOS = frozenset({"approved"})
_RECHAZADOS = frozenset({"rejected", "cancelled"})
_PENDIENTES = frozenset({"pending", "in_process", "authorized", "in_mediation"})
# Un pago en estos estados ya no cambia: las notificaciones llegan tarde y desordenadas.
_FINALES = (EstadoPago.APROBADO, EstadoPago.POR_DEVOLVER, EstadoPago.DEVUELTO)


@dataclass(frozen=True)
class EventoWebhook:
    """Lo que se conserva de la notificación: sin datos del pagador (Ley 29733, RNF-03)."""

    evento_id: str
    payload: dict[str, Any]


def _texto_o_none(valor: Any) -> str | None:
    return valor if isinstance(valor, str) and valor else None


def evento_de(cuerpo: Any, payment_id: str, x_request_id: str | None) -> EventoWebhook:
    """Id del evento (el del cuerpo o, si falta, el ``x-request-id``) y el payload mínimo."""
    cuerpo = cuerpo if isinstance(cuerpo, dict) else {}
    bruto = cuerpo.get("id")
    id_evento = str(bruto) if isinstance(bruto, str | int) and not isinstance(bruto, bool) else None
    id_evento = id_evento or x_request_id or uuid.uuid4().hex
    payload: dict[str, Any] = {
        # El id del pago es el de la consulta firmada, no el del cuerpo (no está firmado).
        "data": {"id": payment_id},
    }
    for campo in ("id", "type", "action", "live_mode", "date_created"):
        valor = cuerpo.get(campo)
        if isinstance(valor, str | int | bool):
            payload[campo] = valor
    return EventoWebhook(evento_id=id_evento[:LARGO_EVENTO_ID], payload=payload)


def es_notificacion_de_pago(cuerpo: Any, tipo_en_consulta: str | None) -> bool:
    tipo = cuerpo.get("type") if isinstance(cuerpo, dict) else None
    return (tipo if isinstance(tipo, str) else tipo_en_consulta) == "payment"


def _total(inscripcion: Inscripcion) -> int:
    return inscripcion.monto_matricula_centimos + inscripcion.monto_plan_centimos


def _motivo_de_devolucion(
    db: Session, inscripcion: Inscripcion, pago_mp: PagoPasarela, pago_id_propio: int | None
) -> str | None:
    """Por qué un pago aprobado en Mercado Pago no se puede aplicar; None si se puede."""
    if pago_mp.moneda != MONEDA or pago_mp.monto_centimos != _total(inscripcion):
        return "El monto o la moneda del pago no coincide con el total de la inscripción."
    aprobado = repository.pago_de_inscripcion(db, inscripcion.id, EstadoPago.APROBADO)
    if aprobado is not None and aprobado.id != pago_id_propio:
        return "La inscripción ya tiene otro pago aprobado."
    estado = service.estado_efectivo(db, inscripcion)
    if estado is EstadoInscripcion.PENDIENTE_PAGO:
        return None
    if estado is EstadoInscripcion.VENCIDA:
        # Pago tardío (§4.3): solo si el alumno no se volvió a inscribir y sigue habiendo cupo.
        if service.tiene_otra_inscripcion_activa(db, inscripcion):
            return "La reserva venció y el alumno ya tiene otra inscripción activa en el periodo."
        if not service.franja_tiene_cupo(db, inscripcion):
            return "La reserva venció y la franja ya no tiene cupos."
        return None
    if estado is EstadoInscripcion.ANULADA:
        return "La inscripción fue anulada."
    return "La inscripción ya estaba pagada."


def _aplicar(
    db: Session, inscripcion: Inscripcion, pago: Pago | None, pago_mp: PagoPasarela
) -> None:
    """Lleva el pago y la inscripción al estado que dice Mercado Pago, sin retroceder."""
    if pago_mp.estado in _APROBADOS:
        nuevo = EstadoPago.APROBADO
    elif pago_mp.estado in _RECHAZADOS:
        nuevo = EstadoPago.RECHAZADO
    elif pago_mp.estado in _PENDIENTES:
        nuevo = EstadoPago.PENDIENTE
    else:
        logger.warning(
            "Pago %s con estado de Mercado Pago sin tratamiento (%s): no se cambia nada.",
            pago_mp.id,
            pago_mp.estado,
        )
        return

    if pago is not None:
        if pago.estado in _FINALES:
            return
        if pago.estado == EstadoPago.RECHAZADO and nuevo == EstadoPago.PENDIENTE:
            return
    elif nuevo == EstadoPago.PENDIENTE and repository.pago_de_inscripcion(
        db, inscripcion.id, EstadoPago.PENDIENTE
    ):
        # ux_pagos_pendiente: uno solo por inscripción. Este se registra cuando se resuelva.
        logger.info("Pago %s pendiente: la inscripción ya tiene otro pendiente.", pago_mp.id)
        return

    motivo: str | None = None
    if nuevo == EstadoPago.APROBADO:
        motivo = _motivo_de_devolucion(db, inscripcion, pago_mp, pago.id if pago else None)
        if motivo is not None:
            nuevo = EstadoPago.POR_DEVOLVER
            logger.warning("Pago %s aprobado que no se aplica: %s", pago_mp.id, motivo)

    if pago is None:
        pago = Pago(
            inscripcion_id=inscripcion.id,
            medio=pago_mp.medio,
            monto_centimos=_total(inscripcion),
            mp_payment_id=pago_mp.id,
        )
    pago.estado = nuevo
    pago.monto_confirmado_centimos = pago_mp.monto_centimos
    pago.mp_status_detail = pago_mp.detalle[:60] if pago_mp.detalle else None
    pago.motivo_devolucion = motivo
    if nuevo == EstadoPago.APROBADO:
        pago.aprobado_en = repository.ahora(db)
        inscripcion.estado = EstadoInscripcion.PENDIENTE_EXAMEN
        inscripcion.codigo_carnet = secrets.token_urlsafe(16)  # 128 bits, para el carnet (VG-19)
    repository.agregar_pago(db, pago)


def procesar_pago(
    db: Session, pasarela: PasarelaPagos, payment_id: str, evento: EventoWebhook
) -> None:
    """Concilia un pago de Mercado Pago en una sola transacción.

    La notificación es solo una señal: el estado y el monto salen de consultar el pago.
    Reconciliar es idempotente, así que un evento repetido se vuelve a conciliar. Si la
    consulta falla, el error sube y se deshace todo (también el evento): Mercado Pago
    reintenta la notificación.
    """
    pago_mp = pasarela.consultar_pago(payment_id)
    repository.registrar_evento(db, evento.evento_id, "payment", payment_id, evento.payload)
    if pago_mp is None:
        # El simulador del panel de Mercado Pago manda un id inventado.
        logger.warning("Mercado Pago no tiene el pago %s.", payment_id)
    else:
        _conciliar(db, pago_mp)
    repository.marcar_evento_procesado(db, evento.evento_id)


def _conciliar(db: Session, pago_mp: PagoPasarela) -> None:
    referencia = pago_mp.referencia
    # Más de 18 dígitos no cabe en un BIGINT: no puede ser el id de una inscripción.
    if (
        referencia is None
        or not referencia.isascii()
        or not referencia.isdecimal()
        or len(referencia) > LARGO_MAX_REFERENCIA
    ):
        logger.warning("Pago %s sin referencia de inscripción válida.", pago_mp.id)
        return
    inscripcion_id = int(referencia)
    if db.get(Inscripcion, inscripcion_id) is None:
        logger.warning("Pago %s de una inscripción que no existe.", pago_mp.id)
        return
    # Orden del §4.4: franja, luego inscripción. Después, el pago: con el bloqueo tomado,
    # una notificación simultánea del mismo pago ya terminó y se ve su resultado.
    inscripcion = service.bloquear(db, inscripcion_id)
    pago = repository.pago_por_mp_id(db, pago_mp.id)
    if pago is not None and pago.inscripcion_id != inscripcion.id:
        logger.warning("Pago %s ya está registrado en otra inscripción.", pago_mp.id)
        return
    _aplicar(db, inscripcion, pago, pago_mp)
