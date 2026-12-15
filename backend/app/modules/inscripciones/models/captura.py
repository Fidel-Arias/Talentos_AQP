"""Capturas del pago por Yape o transferencia que sube el apoderado (cambio C-17).

Antes la familia enviaba la captura por WhatsApp. Ahora queda guardada en su inscripción y
el admin la ve en el panel antes de registrar el pago con el número de operación.
"""

from datetime import datetime

from sqlalchemy import (
    CHAR,
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    func,
)
from sqlalchemy.orm import Mapped, deferred, mapped_column

from app.db.base import Base, IdMixin

TIPOS_PERMITIDOS = ("image/jpeg", "image/png", "image/webp")
TAMANO_MAXIMO = 5 * 1024 * 1024  # 5 MB
MAXIMO_POR_INSCRIPCION = 3


class CapturaPago(IdMixin, Base):
    __tablename__ = "capturas_pago"
    __table_args__ = (
        CheckConstraint(
            "tipo_mime IN (" + ", ".join(f"'{t}'" for t in TIPOS_PERMITIDOS) + ")",
            name="tipo_mime",
        ),
        CheckConstraint(f"tamano_bytes > 0 AND tamano_bytes <= {TAMANO_MAXIMO}", name="tamano"),
    )

    inscripcion_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("inscripciones.id"), index=True
    )
    subida_por: Mapped[int] = mapped_column(BigInteger, ForeignKey("usuarios.id"))
    # Imagen re-codificada, sin metadatos. Diferida: los listados nunca la cargan.
    contenido: Mapped[bytes] = deferred(mapped_column(LargeBinary, nullable=False))
    tipo_mime: Mapped[str] = mapped_column(String(20))
    tamano_bytes: Mapped[int] = mapped_column(Integer)
    # SHA-256 del archivo original: el panel avisa si la misma imagen está en otra inscripción.
    sha256: Mapped[str] = mapped_column(CHAR(64), index=True)
    subida_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
