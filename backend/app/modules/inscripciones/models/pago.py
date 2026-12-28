"""Pagos y eventos de webhook (diseño de datos v0.2, §3.3, §3.4 y §4.2).

Nunca se guardan datos de tarjeta ni el código de aprobación de Yape: la pasarela
los recibe directamente (RNF-03).
"""

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin
from app.modules.inscripciones.models.enums import (
    MEDIOS_MANUALES,
    EstadoPago,
    MedioPago,
    en_sql,
)

PATRON_OPERACION = r"^[A-Za-z0-9]{6,20}$"
_MANUAL = f"medio IN ({en_sql(MEDIOS_MANUALES)})"


class Pago(IdMixin, Base):
    __tablename__ = "pagos"
    __table_args__ = (
        CheckConstraint(f"medio IN ({en_sql(MedioPago)})", name="medio"),
        CheckConstraint(f"estado IN ({en_sql(EstadoPago)})", name="estado"),
        CheckConstraint("monto_centimos > 0", name="monto"),
        CheckConstraint(f"numero_operacion ~ '{PATRON_OPERACION}'", name="numero_operacion"),
        # Todo pago manual registra fecha y responsable; Yape/transferencia también operación.
        CheckConstraint(
            "medio NOT IN ('yape_directo', 'transferencia', 'efectivo') OR "
            "(fecha_operacion IS NOT NULL AND registrado_por IS NOT NULL AND "
            "(medio = 'efectivo' OR numero_operacion IS NOT NULL))",
            name="manual",
        ),
        # Un pago de la pasarela aprobado tiene el id de Mercado Pago.
        CheckConstraint(
            f"{_MANUAL} OR estado IN ('{EstadoPago.PENDIENTE}', '{EstadoPago.RECHAZADO}')"
            " OR mp_payment_id IS NOT NULL",
            name="pasarela",
        ),
        CheckConstraint(
            f"estado <> '{EstadoPago.DEVUELTO}' OR (devuelto_por IS NOT NULL"
            " AND devuelto_en IS NOT NULL AND operacion_devolucion IS NOT NULL)",
            name="devuelto",
        ),
        # Como máximo un pago aprobado por inscripción.
        Index(
            "ux_pagos_aprobado",
            "inscripcion_id",
            unique=True,
            postgresql_where=text(f"estado = '{EstadoPago.APROBADO}'"),
        ),
        # Como máximo un pago pendiente por inscripción: un doble clic en "Pagar" no crea
        # dos pagos ni dos preferencias en Mercado Pago (diseño de datos §4.2).
        Index(
            "ux_pagos_pendiente",
            "inscripcion_id",
            unique=True,
            postgresql_where=text(f"estado = '{EstadoPago.PENDIENTE}'"),
        ),
        # Un voucher no se usa dos veces en el mismo medio.
        Index(
            "ux_pagos_operacion",
            "medio",
            "numero_operacion",
            unique=True,
            postgresql_where=text(_MANUAL),
        ),
        # Bandeja de pagos por devolver.
        Index(
            "ix_pagos_por_devolver",
            "estado",
            postgresql_where=text(f"estado = '{EstadoPago.POR_DEVOLVER}'"),
        ),
    )

    inscripcion_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("inscripciones.id"), index=True
    )
    medio: Mapped[str] = mapped_column(String(20))
    # Monto esperado, calculado por el servidor.
    monto_centimos: Mapped[int] = mapped_column(Integer)
    # Monto que reporta Mercado Pago o que registra el admin; se aprueba solo si coincide.
    monto_confirmado_centimos: Mapped[int | None] = mapped_column(Integer)
    estado: Mapped[str] = mapped_column(String(12))
    mp_payment_id: Mapped[str | None] = mapped_column(String(30), unique=True)
    # Motivo del rechazo, para mostrarlo al apoderado.
    mp_status_detail: Mapped[str | None] = mapped_column(String(60))
    # Se envía como X-Idempotency-Key a Mercado Pago.
    idempotency_key: Mapped[uuid.UUID] = mapped_column(
        Uuid, unique=True, server_default=text("gen_random_uuid()")
    )
    numero_operacion: Mapped[str | None] = mapped_column(String(20))
    fecha_operacion: Mapped[date | None] = mapped_column(Date)
    registrado_por: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("usuarios.id"))
    aprobado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    motivo_devolucion: Mapped[str | None] = mapped_column(String(200))
    operacion_devolucion: Mapped[str | None] = mapped_column(String(30))
    devuelto_por: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("usuarios.id"))
    devuelto_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Lo actualiza el trigger tg_pagos_actualizado.
    actualizado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class WebhookEvento(IdMixin, Base):
    __tablename__ = "webhook_eventos"
    __table_args__ = (UniqueConstraint("proveedor", "evento_id"),)

    proveedor: Mapped[str] = mapped_column(String(20), server_default=text("'mercadopago'"))
    evento_id: Mapped[str] = mapped_column(String(60))
    tipo: Mapped[str] = mapped_column(String(40))  # "payment"
    mp_payment_id: Mapped[str | None] = mapped_column(String(30), index=True)
    # Solo id, type, action, data.id, live_mode y date_created: sin datos del pagador.
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    recibido_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    procesado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
