"""Punto de entrada de la API de Talentos AQP."""

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.errors import registrar_manejadores
from app.modules.auth.router import router as auth_router
from app.modules.inscripciones.admin_router import router as inscripciones_admin_router
from app.modules.inscripciones.router import router as inscripciones_router
from app.modules.inscripciones.router import router_desarrollo as inscripciones_desarrollo
from app.modules.inscripciones.webhook_router import router as webhook_router


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Talentos AQP API",
        version="0.1.0",
        # Documentación interactiva desactivada en producción (OWASP A05).
        docs_url=None if settings.es_produccion else "/api/docs",
        redoc_url=None,
        openapi_url=None if settings.es_produccion else "/api/openapi.json",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origenes,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    registrar_manejadores(app)

    api = APIRouter(prefix="/api/v1")

    @api.get("/health", tags=["sistema"])
    def health() -> dict[str, str]:
        return {"estado": "ok"}

    api.include_router(auth_router)
    api.include_router(inscripciones_admin_router)
    api.include_router(inscripciones_router)
    api.include_router(webhook_router)
    # Comprobante de ejemplo (VG-10): solo en desarrollo, nunca en producción.
    if settings.entorno == "desarrollo":
        api.include_router(inscripciones_desarrollo)

    app.include_router(api)
    return app


app = create_app()
