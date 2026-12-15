"""Configuración de la aplicación leída desde variables de entorno (.env)."""

import logging
import re
from functools import lru_cache

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)

# Valor solo para desarrollo y tests. En producción JWT_SECRET es obligatorio.
_JWT_SECRET_DESARROLLO = "solo-desarrollo-no-usar-en-produccion-0123456789"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    entorno: str = "desarrollo"  # desarrollo | produccion
    database_url: str = "postgresql+psycopg://talentos:talentos@localhost:5432/talentos"
    cors_origenes: list[str] = ["http://localhost:5173"]
    zona_horaria: str = "America/Lima"

    # Autenticación (VG-25). JWT_SECRET: al menos 32 caracteres aleatorios.
    jwt_secret: str = _JWT_SECRET_DESARROLLO
    jwt_minutos: int = 15
    refresh_dias: int = 7
    # Correo del primer admin (python -m app.modules.auth.crear_admin).
    admin_correo: str = ""

    # Mercado Pago (credenciales de PRUEBA en desarrollo; nunca en el repo)
    mp_access_token: str = ""
    mp_public_key: str = ""
    mp_webhook_secret: str = ""
    # URL pública del sitio (sin "/" final): a donde Mercado Pago devuelve al apoderado.
    url_publica: str = "http://localhost:5173"

    # Pago manual (RF-11, P-06): a dónde yapea o transfiere el apoderado. Solo en .env de
    # producción, nunca en el repo. Vacíos = el sitio no muestra esa opción.
    pago_titular: str = ""
    pago_yape: str = ""
    pago_banco: str = ""
    pago_cuenta: str = ""
    pago_cci: str = ""

    # WhatsApp de la academia, con código de país y solo dígitos (51900000000). Vacío o
    # inválido = el sitio no muestra contacto.
    contacto_whatsapp: str | None = None

    @field_validator("contacto_whatsapp", mode="before")
    @classmethod
    def _normalizar_whatsapp(cls, valor: object) -> str | None:
        """Quita espacios, "+", "-" y paréntesis. Si no quedan de 10 a 15 dígitos devuelve
        None y avisa sin imprimir el valor: un dato mal escrito no debe impedir arrancar."""
        if valor is None:
            return None
        numero = re.sub(r"[\s+\-()]", "", str(valor))
        if not numero:
            return None
        if not re.fullmatch(r"\d{10,15}", numero):
            logger.warning("CONTACTO_WHATSAPP no es válido (10 a 15 dígitos con código de país).")
            return None
        return numero

    @model_validator(mode="after")
    def _validar_secretos(self) -> "Settings":
        if not self.jwt_secret and not self.es_produccion:
            self.jwt_secret = _JWT_SECRET_DESARROLLO  # JWT_SECRET= vacío en .env de desarrollo
        if self.es_produccion and (
            self.jwt_secret == _JWT_SECRET_DESARROLLO or len(self.jwt_secret) < 32
        ):
            raise ValueError("JWT_SECRET debe definirse en producción (mínimo 32 caracteres).")
        return self

    @property
    def es_produccion(self) -> bool:
        return self.entorno == "produccion"


@lru_cache
def get_settings() -> Settings:
    return Settings()
