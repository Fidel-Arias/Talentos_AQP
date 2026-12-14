"""Primitivas de seguridad: hash de contraseñas, access JWT y refresh tokens opacos."""

import hashlib
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import get_settings

# Argon2id con los parámetros recomendados por argon2-cffi (RFC 9106, perfil de baja memoria).
_hasher = PasswordHasher()
# Hash de relleno: el login verifica contra él cuando el correo no existe, para que el
# tiempo de respuesta no revele qué correos están registrados.
_HASH_FICTICIO = _hasher.hash("contraseña-ficticia-para-igualar-tiempos")

_ALGORITMO = "HS256"


def hashear_contrasena(contrasena: str) -> str:
    return _hasher.hash(contrasena)


def verificar_contrasena(hash_guardado: str | None, contrasena: str) -> bool:
    try:
        return _hasher.verify(hash_guardado or _HASH_FICTICIO, contrasena) and bool(hash_guardado)
    except (VerificationError, InvalidHashError):
        return False


def necesita_rehash(hash_guardado: str) -> bool:
    return _hasher.check_needs_rehash(hash_guardado)


@dataclass(frozen=True)
class TokenAcceso:
    token: str
    expira_en_segundos: int


@dataclass(frozen=True)
class ClaimsAcceso:
    usuario_id: int
    rol: str


def emitir_access_token(usuario_id: int, rol: str) -> TokenAcceso:
    settings = get_settings()
    ahora = datetime.now(UTC)
    duracion = timedelta(minutes=settings.jwt_minutos)
    claims = {
        "sub": str(usuario_id),
        "rol": rol,
        "tipo": "access",
        "iat": ahora,
        "exp": ahora + duracion,
    }
    token = jwt.encode(claims, settings.jwt_secret, algorithm=_ALGORITMO)
    return TokenAcceso(token=token, expira_en_segundos=int(duracion.total_seconds()))


def leer_access_token(token: str) -> ClaimsAcceso | None:
    """Valida firma y vencimiento sin ir a la BD. ``None`` si el token no sirve."""
    try:
        claims = jwt.decode(
            token,
            get_settings().jwt_secret,
            algorithms=[_ALGORITMO],
            options={"require": ["sub", "exp", "rol", "tipo"]},
        )
        if claims["tipo"] != "access":
            return None
        return ClaimsAcceso(usuario_id=int(claims["sub"]), rol=str(claims["rol"]))
    except (jwt.PyJWTError, ValueError):
        return None


def generar_refresh_token() -> str:
    """Token opaco de 256 bits. Solo viaja en la cookie; en la BD se guarda su hash."""
    return secrets.token_urlsafe(32)


def hash_refresh_token(token: str) -> str:
    # SHA-256 basta: el token es aleatorio de alta entropía (no es una contraseña).
    return hashlib.sha256(token.encode()).hexdigest()
