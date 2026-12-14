"""Dependencias reutilizables para los demás módulos.

Uso::

    from app.modules.auth.dependencies import UsuarioActualDep, require_role

    @router.get("/mis-alumnos")
    def listar(usuario: UsuarioActualDep, db: DbSession) -> ...: ...

    @router.post("/pagos/yape", dependencies=[Depends(require_role("admin"))])
    def registrar_yape(...) -> ...: ...

El access token se valida sin ir a la BD (PLAN.md §3): un usuario desactivado
conserva el acceso como máximo ``JWT_MINUTOS``; el refresh sí lo comprueba.
"""

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.errors import NoAutenticado, NoAutorizado
from app.modules.auth.models import Rol
from app.modules.auth.seguridad import ClaimsAcceso, leer_access_token

_bearer = HTTPBearer(auto_error=False)


def usuario_actual(
    credenciales: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> ClaimsAcceso:
    if credenciales is None or credenciales.scheme.lower() != "bearer":
        raise NoAutenticado()
    claims = leer_access_token(credenciales.credentials)
    if claims is None:
        raise NoAutenticado("Tu sesión expiró. Vuelve a iniciar sesión.")
    return claims


UsuarioActualDep = Annotated[ClaimsAcceso, Depends(usuario_actual)]


def require_role(*roles: Rol | str) -> Callable[[ClaimsAcceso], ClaimsAcceso]:
    """Dependencia que exige uno de los roles dados; devuelve el usuario actual."""
    permitidos = {Rol(r) for r in roles}

    def _verificar(usuario: UsuarioActualDep) -> ClaimsAcceso:
        if usuario.rol not in permitidos:
            raise NoAutorizado()
        return usuario

    return _verificar
