"""Reglas de negocio de autenticación: registro, login, rotación de refresh y logout."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import CorreoYaRegistrado, CredencialesInvalidas, NoAutenticado, NoEncontrado
from app.modules.auth import repository, seguridad
from app.modules.auth.limitador import limitador_login
from app.modules.auth.models import Rol, Sesion, Usuario
from app.modules.auth.schemas import LoginEntrada, RegistroEntrada


@dataclass(frozen=True)
class SesionEmitida:
    acceso: seguridad.TokenAcceso
    refresh_token: str
    usuario: Usuario


def normalizar_email(correo: str) -> str:
    return correo.strip().lower()


def registrar(db: Session, datos: RegistroEntrada) -> Usuario:
    """Registro público: siempre con rol apoderado (los admins se crean por comando)."""
    email = normalizar_email(datos.correo)
    if repository.obtener_usuario_por_email(db, email) is not None:
        raise CorreoYaRegistrado()
    usuario = Usuario(
        email=email,
        password_hash=seguridad.hashear_contrasena(datos.contrasena),
        nombres=datos.nombres,
        apellidos=datos.apellidos,
        telefono=datos.telefono,
        rol=Rol.APODERADO,
    )
    try:
        return repository.crear_usuario(db, usuario)
    except IntegrityError as exc:  # Dos registros simultáneos con el mismo correo.
        raise CorreoYaRegistrado() from exc


def crear_usuario_admin(
    db: Session, correo: str, contrasena: str, nombres: str, apellidos: str
) -> Usuario:
    email = normalizar_email(correo)
    if repository.obtener_usuario_por_email(db, email) is not None:
        raise CorreoYaRegistrado()
    return repository.crear_usuario(
        db,
        Usuario(
            email=email,
            password_hash=seguridad.hashear_contrasena(contrasena),
            nombres=nombres,
            apellidos=apellidos,
            rol=Rol.ADMIN,
        ),
    )


def iniciar_sesion(
    db: Session, datos: LoginEntrada, ip: str, user_agent: str | None
) -> SesionEmitida:
    email = normalizar_email(datos.correo)
    limitador_login.registrar(f"{ip}|{email}")

    usuario = repository.obtener_usuario_por_email(db, email)
    # Se verifica siempre (aunque el usuario no exista) para no filtrar correos por tiempo.
    valida = seguridad.verificar_contrasena(
        usuario.password_hash if usuario else None, datos.contrasena
    )
    if usuario is None or not valida or not usuario.activo:
        raise CredencialesInvalidas()

    assert usuario.password_hash is not None  # verificar_contrasena devolvió True
    if seguridad.necesita_rehash(usuario.password_hash):
        usuario.password_hash = seguridad.hashear_contrasena(datos.contrasena)

    return _emitir(db, usuario, familia_id=uuid.uuid4(), user_agent=user_agent)


def renovar(db: Session, refresh_token: str | None, user_agent: str | None) -> SesionEmitida:
    """Rota el refresh token. Si llega uno ya usado o revocado, revoca toda su familia."""
    if not refresh_token:
        raise NoAutenticado()
    ahora = datetime.now(UTC)
    sesion = repository.obtener_sesion_por_hash_para_actualizar(
        db, seguridad.hash_refresh_token(refresh_token)
    )
    if sesion is None:
        raise NoAutenticado()

    if sesion.revocada_en is not None:
        # Reuso: alguien presentó un token ya rotado (posible robo). Se corta la cadena
        # completa y se confirma ANTES de responder con error (get_db haría rollback).
        repository.revocar_familia(db, sesion.familia_id, ahora)
        db.commit()
        raise NoAutenticado("Tu sesión se cerró por seguridad. Vuelve a iniciar sesión.")

    if sesion.expira_en <= ahora:
        raise NoAutenticado("Tu sesión venció. Vuelve a iniciar sesión.")

    usuario = repository.obtener_usuario(db, sesion.usuario_id)
    if usuario is None or not usuario.activo:
        repository.revocar_familia(db, sesion.familia_id, ahora)
        db.commit()
        raise NoAutenticado()

    sesion.revocada_en = ahora
    return _emitir(db, usuario, familia_id=sesion.familia_id, user_agent=user_agent)


def cerrar_sesion(db: Session, refresh_token: str | None) -> None:
    """Revoca la sesión actual. Es idempotente: sin cookie o ya revocada, no hace nada."""
    if not refresh_token:
        return
    sesion = repository.obtener_sesion_por_hash_para_actualizar(
        db, seguridad.hash_refresh_token(refresh_token)
    )
    if sesion is not None and sesion.revocada_en is None:
        sesion.revocada_en = datetime.now(UTC)


def obtener_usuario(db: Session, usuario_id: int) -> Usuario:
    usuario = repository.obtener_usuario(db, usuario_id)
    if usuario is None:
        raise NoEncontrado("El usuario no existe.")
    return usuario


def _emitir(
    db: Session, usuario: Usuario, familia_id: uuid.UUID, user_agent: str | None
) -> SesionEmitida:
    refresh_token = seguridad.generar_refresh_token()
    repository.crear_sesion(
        db,
        Sesion(
            usuario_id=usuario.id,
            refresh_token_hash=seguridad.hash_refresh_token(refresh_token),
            familia_id=familia_id,
            user_agent=(user_agent or None) and user_agent[:200],
            expira_en=datetime.now(UTC) + timedelta(days=get_settings().refresh_dias),
        ),
    )
    return SesionEmitida(
        acceso=seguridad.emitir_access_token(usuario.id, usuario.rol),
        refresh_token=refresh_token,
        usuario=usuario,
    )
