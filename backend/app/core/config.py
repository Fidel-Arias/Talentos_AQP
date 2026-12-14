"""Configuración de la aplicación leída desde variables de entorno (.env)."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    entorno: str = "desarrollo"  # desarrollo | produccion
    database_url: str = "postgresql+psycopg://talentos:talentos@localhost:5432/talentos"
    cors_origenes: list[str] = ["http://localhost:5173"]
    zona_horaria: str = "America/Lima"

    # Mercado Pago (credenciales de PRUEBA en desarrollo; nunca en el repo)
    mp_access_token: str = ""
    mp_public_key: str = ""
    mp_webhook_secret: str = ""

    @property
    def es_produccion(self) -> bool:
        return self.entorno == "produccion"


@lru_cache
def get_settings() -> Settings:
    return Settings()
