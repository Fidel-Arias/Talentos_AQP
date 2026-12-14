"""Consultas SQLAlchemy de usuarios y sesiones."""

import uuid
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.modules.auth.models import Sesion, Usuario


def obtener_usuario(db: Session, usuario_id: int) -> Usuario | None:
    return db.get(Usuario, usuario_id)


def obtener_usuario_por_email(db: Session, email: str) -> Usuario | None:
    return db.scalar(select(Usuario).where(Usuario.email == email))


def crear_usuario(db: Session, usuario: Usuario) -> Usuario:
    db.add(usuario)
    db.flush()  # La violación de UNIQUE salta aquí y no al confirmar.
    return usuario


def crear_sesion(db: Session, sesion: Sesion) -> Sesion:
    db.add(sesion)
    db.flush()
    return sesion


def obtener_sesion_por_hash_para_actualizar(db: Session, token_hash: str) -> Sesion | None:
    """Bloquea la fila: dos refresh simultáneos con el mismo token no rotan dos veces."""
    return db.scalar(
        select(Sesion).where(Sesion.refresh_token_hash == token_hash).with_for_update()
    )


def revocar_familia(db: Session, familia_id: uuid.UUID, ahora: datetime) -> None:
    db.execute(
        update(Sesion)
        .where(Sesion.familia_id == familia_id, Sesion.revocada_en.is_(None))
        .values(revocada_en=ahora)
    )
