"""Tablas ``usuarios`` y ``sesiones`` (docs/inscripciones/03-diseno-datos.md v0.2, §3.1)."""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    Uuid,
    false,
    func,
    true,
)
from sqlalchemy.dialects.postgresql import CHAR
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin


class Rol(StrEnum):
    APODERADO = "apoderado"
    ENTRENADOR = "entrenador"
    ADMIN = "admin"


def _en(valores: type[StrEnum]) -> str:
    return ", ".join(f"'{v.value}'" for v in valores)


# Mismo patrón que el CHECK de la tabla; el schema de entrada lo reutiliza.
PATRON_TELEFONO = r"^\+?[0-9]{9,14}$"


class Usuario(IdMixin, Base):
    __tablename__ = "usuarios"
    __table_args__ = (
        CheckConstraint(f"rol IN ({_en(Rol)})", name="rol"),
        CheckConstraint(f"telefono ~ '{PATRON_TELEFONO}'", name="telefono"),
        CheckConstraint(
            "password_hash IS NOT NULL OR google_sub IS NOT NULL", name="metodo_acceso"
        ),
    )

    # Se guarda en minúsculas (lo normaliza el service).
    email: Mapped[str] = mapped_column(String(254), unique=True)
    email_verificado: Mapped[bool] = mapped_column(Boolean, server_default=false())
    # Argon2id. NULL si solo entra con Google (VG-29).
    password_hash: Mapped[str | None] = mapped_column(String(255))
    google_sub: Mapped[str | None] = mapped_column(String(255), unique=True)
    nombres: Mapped[str] = mapped_column(String(100))
    apellidos: Mapped[str] = mapped_column(String(100))
    telefono: Mapped[str | None] = mapped_column(String(15))
    rol: Mapped[str] = mapped_column(String(12))
    activo: Mapped[bool] = mapped_column(Boolean, server_default=true())
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Sesion(IdMixin, Base):
    __tablename__ = "sesiones"

    usuario_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("usuarios.id", ondelete="CASCADE"), index=True
    )
    # SHA-256 (hex) del refresh token. Nunca el token en claro.
    refresh_token_hash: Mapped[str] = mapped_column(CHAR(64), unique=True)
    # Cadena de rotación: si se reutiliza un token viejo, se revoca toda la familia.
    familia_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    user_agent: Mapped[str | None] = mapped_column(String(200))
    expira_en: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revocada_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
