"""Endpoints de autenticación con correo y contraseña (VG-25)."""

from typing import Annotated

from fastapi import APIRouter, Cookie, Request, Response, status

from app.core.config import get_settings
from app.db.session import DbSession, RutaTransaccional
from app.modules.auth import service
from app.modules.auth.dependencies import UsuarioActualDep
from app.modules.auth.schemas import LoginEntrada, RegistroEntrada, TokenSalida, UsuarioSalida

router = APIRouter(prefix="/auth", tags=["auth"], route_class=RutaTransaccional)

COOKIE_REFRESH = "refresh_token"
# La cookie solo viaja a las rutas de auth (/refresh y /logout), no al resto de la API.
RUTA_COOKIE = "/api/v1/auth"

RefreshCookie = Annotated[str | None, Cookie(alias=COOKIE_REFRESH)]


def _ip(request: Request) -> str:
    # Detrás de un proxy, uvicorn debe correr con --proxy-headers para ver la IP real.
    return request.client.host if request.client else "desconocida"


def _responder_sesion(response: Response, emitida: service.SesionEmitida) -> TokenSalida:
    response.set_cookie(
        COOKIE_REFRESH,
        emitida.refresh_token,
        max_age=get_settings().refresh_dias * 24 * 3600,
        path=RUTA_COOKIE,
        httponly=True,
        secure=True,
        samesite="strict",
    )
    response.headers["Cache-Control"] = "no-store"
    return TokenSalida(
        access_token=emitida.acceso.token,
        expires_in=emitida.acceso.expira_en_segundos,
        usuario=UsuarioSalida.model_validate(emitida.usuario),
    )


@router.post("/registro", status_code=status.HTTP_201_CREATED)
def registro(datos: RegistroEntrada, db: DbSession) -> UsuarioSalida:
    return UsuarioSalida.model_validate(service.registrar(db, datos))


@router.post("/login")
def login(datos: LoginEntrada, request: Request, response: Response, db: DbSession) -> TokenSalida:
    emitida = service.iniciar_sesion(
        db, datos, ip=_ip(request), user_agent=request.headers.get("user-agent")
    )
    return _responder_sesion(response, emitida)


@router.post("/refresh")
def refresh(
    request: Request, response: Response, db: DbSession, refresh_token: RefreshCookie = None
) -> TokenSalida:
    emitida = service.renovar(db, refresh_token, user_agent=request.headers.get("user-agent"))
    return _responder_sesion(response, emitida)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response, db: DbSession, refresh_token: RefreshCookie = None) -> None:
    service.cerrar_sesion(db, refresh_token)
    response.delete_cookie(
        COOKIE_REFRESH, path=RUTA_COOKIE, httponly=True, secure=True, samesite="strict"
    )


@router.get("/yo")
def yo(usuario: UsuarioActualDep, db: DbSession) -> UsuarioSalida:
    return UsuarioSalida.model_validate(service.obtener_usuario(db, usuario.usuario_id))
