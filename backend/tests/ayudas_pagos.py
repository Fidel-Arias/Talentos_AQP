"""Ayudas de los tests de pagos (VG-9): pasarela falsa y webhooks firmados."""

import hashlib
import hmac
import secrets
import threading
from typing import Any

from fastapi import FastAPI

from app.modules.inscripciones.models.enums import MedioPago
from app.modules.inscripciones.pasarela import (
    PagoPasarela,
    SolicitudPreferencia,
    obtener_pasarela,
)

SECRETO = "secreto-de-prueba-del-webhook"
INIT_POINT = "https://www.mercadopago.com.pe/checkout/v1/redirect?pref_id=PRUEBA-1"
WEBHOOKS = "/api/v1/webhooks/mercadopago"


class PasarelaFalsa:
    """Reemplaza a Mercado Pago: guarda lo que se le pide y responde lo que se le prepara."""

    def __init__(self) -> None:
        self.preferencias: list[SolicitudPreferencia] = []
        self.consultas: list[str] = []
        self.busquedas: list[str] = []
        self.pagos: dict[str, PagoPasarela] = {}
        self.error: Exception | None = None
        # Para las pruebas de concurrencia: las consultas esperan a que lleguen todas.
        self.barrera: threading.Barrier | None = None

    def crear_preferencia(self, solicitud: SolicitudPreferencia) -> str:
        if self.error is not None:
            raise self.error
        self.preferencias.append(solicitud)
        return INIT_POINT

    def consultar_pago(self, pago_id: str) -> PagoPasarela | None:
        self.consultas.append(pago_id)
        if self.barrera is not None:
            self.barrera.wait(timeout=30)
        if self.error is not None:
            raise self.error
        return self.pagos.get(pago_id)

    def buscar_pagos(self, referencia: str) -> list[PagoPasarela]:
        self.busquedas.append(referencia)
        if self.error is not None:
            raise self.error
        return [p for p in self.pagos.values() if p.referencia == referencia]

    def pago(
        self,
        pago_id: str,
        inscripcion_id: int | str | None,
        estado: str = "approved",
        monto_centimos: int = 21000,
        moneda: str = "PEN",
        detalle: str | None = "accredited",
        medio: MedioPago = MedioPago.TARJETA_PASARELA,
    ) -> PagoPasarela:
        pago = PagoPasarela(
            id=pago_id,
            estado=estado,
            detalle=detalle,
            monto_centimos=monto_centimos,
            moneda=moneda,
            referencia=None if inscripcion_id is None else str(inscripcion_id),
            medio=medio,
        )
        self.pagos[pago_id] = pago
        return pago


def instalar(app: FastAPI, pasarela: PasarelaFalsa) -> None:
    app.dependency_overrides[obtener_pasarela] = lambda: pasarela


def firmar(
    data_id: str | None, request_id: str, ts: str = "1765800000", secreto: str = SECRETO
) -> str:
    """Cabecera ``x-signature`` real: HMAC-SHA256 del manifiesto de Mercado Pago."""
    id_ = "" if data_id is None else f"id:{data_id};"
    manifiesto = f"{id_}request-id:{request_id};ts:{ts};"
    hash_ = hmac.new(secreto.encode(), manifiesto.encode(), hashlib.sha256).hexdigest()
    return f"ts={ts},v1={hash_}"


def evento(pago_id: str, evento_id: str | int | None = None, **extra: Any) -> dict[str, Any]:
    """Cuerpo de una notificación ``payment`` (con campos de más, que no se deben guardar)."""
    cuerpo: dict[str, Any] = {
        "id": evento_id if evento_id is not None else secrets.randbelow(10**9) + 1,
        "type": "payment",
        "action": "payment.updated",
        "api_version": "v1",
        "data": {"id": pago_id},
        "date_created": "2026-12-15T10:00:00Z",
        "live_mode": False,
        "user_id": "123456",
    }
    cuerpo.update(extra)
    return cuerpo
