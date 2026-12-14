"""Modelos Pydantic de entrada y salida del módulo de autenticación."""

from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, EmailStr, Field, StringConstraints

from app.modules.auth.models import PATRON_TELEFONO, Rol

Nombre = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Correo = Annotated[EmailStr, Field(max_length=254)]
Contrasena = Annotated[str, Field(min_length=8, max_length=128)]


def _limpiar_telefono(valor: object) -> object:
    # Acepta "987 654 321" o "987-654-321" y guarda solo dígitos (y el + inicial).
    if isinstance(valor, str):
        return valor.replace(" ", "").replace("-", "")
    return valor


Telefono = Annotated[
    str, BeforeValidator(_limpiar_telefono), StringConstraints(pattern=PATRON_TELEFONO)
]


class RegistroEntrada(BaseModel):
    nombres: Nombre
    apellidos: Nombre
    correo: Correo
    telefono: Telefono
    contrasena: Contrasena


class LoginEntrada(BaseModel):
    correo: Correo
    # Sin mínimo: una contraseña corta simplemente no coincide (no se revela la regla).
    contrasena: Annotated[str, Field(min_length=1, max_length=128)]


class UsuarioSalida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombres: str
    apellidos: str
    correo: str = Field(validation_alias="email")
    telefono: str | None
    rol: Rol


class TokenSalida(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    usuario: UsuarioSalida
