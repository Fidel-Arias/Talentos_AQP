"""Pruebas del módulo de autenticación (VG-25) contra PostgreSQL real."""

from typing import Any

import httpx
import pytest
from fastapi import APIRouter, Depends
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db.session import SessionLocal
from app.main import create_app
from app.modules.auth import service
from app.modules.auth.dependencies import UsuarioActualDep, require_role
from app.modules.auth.models import Rol, Sesion, Usuario
from app.modules.auth.router import COOKIE_REFRESH
from app.modules.auth.seguridad import ClaimsAcceso

BASE = "/api/v1/auth"
CONTRASENA = "clave-segura-123"


def _datos_registro(**cambios: Any) -> dict[str, Any]:
    datos = {
        "nombres": "María",
        "apellidos": "Quispe Mamani",
        "correo": "Maria@Ejemplo.com",
        "telefono": "987 654 321",
        "contrasena": CONTRASENA,
    }
    return {**datos, **cambios}


def _registrar(client: TestClient, **cambios: Any) -> dict[str, Any]:
    respuesta = client.post(f"{BASE}/registro", json=_datos_registro(**cambios))
    assert respuesta.status_code == 201, respuesta.text
    cuerpo: dict[str, Any] = respuesta.json()
    return cuerpo


def _login(
    client: TestClient, correo: str = "maria@ejemplo.com", contrasena: str = CONTRASENA
) -> httpx.Response:
    return client.post(f"{BASE}/login", json={"correo": correo, "contrasena": contrasena})


def _sesiones() -> list[Sesion]:
    with SessionLocal() as db:
        return list(db.scalars(select(Sesion).order_by(Sesion.id)))


# --- Registro -----------------------------------------------------------------


def test_registro_crea_apoderado_con_contrasena_hasheada(client: TestClient) -> None:
    cuerpo = _registrar(client)

    assert cuerpo["correo"] == "maria@ejemplo.com"  # normalizado a minúsculas
    assert cuerpo["telefono"] == "987654321"
    assert cuerpo["rol"] == "apoderado"
    assert "contrasena" not in cuerpo and "password_hash" not in cuerpo
    with SessionLocal() as db:
        usuario = db.scalars(select(Usuario)).one()
    assert usuario.password_hash is not None
    assert usuario.password_hash.startswith("$argon2id$")
    assert CONTRASENA not in usuario.password_hash


def test_registro_no_permite_elegir_rol(client: TestClient) -> None:
    cuerpo = _registrar(client, rol="admin")
    assert cuerpo["rol"] == "apoderado"


def test_registro_con_correo_duplicado_devuelve_409(client: TestClient) -> None:
    _registrar(client)
    respuesta = client.post(f"{BASE}/registro", json=_datos_registro(correo="MARIA@ejemplo.com"))
    assert respuesta.status_code == 409
    assert respuesta.json()["codigo"] == "CORREO_YA_REGISTRADO"


@pytest.mark.parametrize(
    ("campo", "valor"),
    [
        ("contrasena", "corta12"),
        ("correo", "no-es-correo"),
        ("telefono", "12345"),
        ("nombres", " "),
    ],
)
def test_registro_valida_datos(client: TestClient, campo: str, valor: str) -> None:
    respuesta = client.post(f"{BASE}/registro", json=_datos_registro(**{campo: valor}))
    assert respuesta.status_code == 422
    assert respuesta.json()["detalle"][0]["campo"] == campo


# --- Login --------------------------------------------------------------------


def test_login_correcto_devuelve_access_y_cookie_refresh(client: TestClient) -> None:
    _registrar(client)
    respuesta = _login(client, correo="MARIA@ejemplo.com")

    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo["token_type"] == "bearer"
    assert cuerpo["expires_in"] == 15 * 60
    assert cuerpo["usuario"]["correo"] == "maria@ejemplo.com"
    assert "refresh" not in str(cuerpo).lower()  # el refresh solo va en la cookie

    cookie = respuesta.headers["set-cookie"]
    assert cookie.startswith(f"{COOKIE_REFRESH}=")
    for atributo in ("HttpOnly", "Secure", "SameSite=strict", "Path=/api/v1/auth"):
        assert atributo.lower() in cookie.lower()

    sesiones = _sesiones()
    assert len(sesiones) == 1
    token = client.cookies[COOKIE_REFRESH]
    assert sesiones[0].refresh_token_hash != token  # guardado hasheado
    assert len(sesiones[0].refresh_token_hash) == 64


def test_login_con_contrasena_incorrecta_devuelve_401(client: TestClient) -> None:
    _registrar(client)
    respuesta = _login(client, contrasena="otra-clave-999")
    assert respuesta.status_code == 401
    assert respuesta.json()["codigo"] == "CREDENCIALES_INVALIDAS"
    assert COOKIE_REFRESH not in client.cookies


def test_login_con_correo_inexistente_devuelve_el_mismo_401(client: TestClient) -> None:
    respuesta = _login(client, correo="nadie@ejemplo.com")
    assert respuesta.status_code == 401
    assert respuesta.json()["codigo"] == "CREDENCIALES_INVALIDAS"


def test_login_de_usuario_inactivo_devuelve_401(client: TestClient) -> None:
    _registrar(client)
    with SessionLocal.begin() as db:
        db.scalars(select(Usuario)).one().activo = False
    assert _login(client).status_code == 401


def test_login_limita_a_5_intentos_por_minuto(client: TestClient) -> None:
    _registrar(client)
    for _ in range(5):
        assert _login(client, contrasena="incorrecta").status_code == 401
    respuesta = _login(client)  # aunque ahora sea la correcta
    assert respuesta.status_code == 429
    assert respuesta.json()["codigo"] == "DEMASIADOS_INTENTOS"
    # El límite es por IP + correo: otro correo no queda bloqueado.
    assert _login(client, correo="otro@ejemplo.com").status_code == 401


# --- /yo y dependencias -------------------------------------------------------


def test_yo_devuelve_el_usuario_actual(client: TestClient) -> None:
    _registrar(client)
    token = _login(client).json()["access_token"]
    respuesta = client.get(f"{BASE}/yo", headers={"Authorization": f"Bearer {token}"})
    assert respuesta.status_code == 200
    assert respuesta.json()["nombres"] == "María"


@pytest.mark.parametrize("cabecera", [None, "Bearer no-es-un-jwt", "Basic abc"])
def test_yo_sin_token_valido_devuelve_401(client: TestClient, cabecera: str | None) -> None:
    headers = {"Authorization": cabecera} if cabecera else {}
    respuesta = client.get(f"{BASE}/yo", headers=headers)
    assert respuesta.status_code == 401
    assert respuesta.json()["codigo"] == "NO_AUTENTICADO"


def _cliente_con_ruta_admin() -> TestClient:
    app = create_app()
    router = APIRouter()

    @router.get("/prueba/admin")
    def solo_admin(
        usuario: ClaimsAcceso = Depends(require_role(Rol.ADMIN)),  # noqa: B008
    ) -> dict[str, int]:
        return {"id": usuario.usuario_id}

    @router.get("/prueba/cualquiera")
    def cualquiera(usuario: UsuarioActualDep) -> dict[str, str]:
        return {"rol": usuario.rol}

    app.include_router(router)
    return TestClient(app, base_url="https://testserver")


def test_require_role_deniega_a_un_apoderado(client: TestClient) -> None:
    _registrar(client)
    token = _login(client).json()["access_token"]
    cliente = _cliente_con_ruta_admin()
    headers = {"Authorization": f"Bearer {token}"}

    respuesta = cliente.get("/prueba/admin", headers=headers)
    assert respuesta.status_code == 403
    assert respuesta.json()["codigo"] == "NO_AUTORIZADO"
    assert cliente.get("/prueba/cualquiera", headers=headers).json() == {"rol": "apoderado"}


def test_require_role_permite_al_admin(client: TestClient) -> None:
    with SessionLocal.begin() as db:
        admin = service.crear_usuario_admin(db, "Admin@Talentos.pe", CONTRASENA, "Ana", "Admin")
        admin_id = admin.id
    token = _login(client, correo="admin@talentos.pe").json()["access_token"]

    respuesta = _cliente_con_ruta_admin().get(
        "/prueba/admin", headers={"Authorization": f"Bearer {token}"}
    )
    assert respuesta.status_code == 200
    assert respuesta.json() == {"id": admin_id}


# --- Refresh y logout ---------------------------------------------------------


def test_refresh_rota_el_token(client: TestClient) -> None:
    _registrar(client)
    _login(client)
    token_viejo = client.cookies[COOKIE_REFRESH]

    respuesta = client.post(f"{BASE}/refresh")

    assert respuesta.status_code == 200
    assert respuesta.json()["access_token"]
    token_nuevo = client.cookies[COOKIE_REFRESH]
    assert token_nuevo != token_viejo
    viejo, nuevo = _sesiones()
    assert viejo.revocada_en is not None
    assert nuevo.revocada_en is None
    assert nuevo.familia_id == viejo.familia_id


def test_refresh_sin_cookie_devuelve_401(client: TestClient) -> None:
    respuesta = client.post(f"{BASE}/refresh")
    assert respuesta.status_code == 401
    assert respuesta.json()["codigo"] == "NO_AUTENTICADO"


def test_reusar_un_refresh_viejo_revoca_toda_la_familia(client: TestClient) -> None:
    _registrar(client)
    _login(client)
    token_viejo = client.cookies[COOKIE_REFRESH]
    assert client.post(f"{BASE}/refresh").status_code == 200
    token_vigente = client.cookies[COOKIE_REFRESH]

    # Un atacante presenta el token ya rotado.
    atacante = TestClient(client.app, base_url="https://testserver")
    atacante.cookies.set(COOKIE_REFRESH, token_viejo, path="/api/v1/auth")
    assert atacante.post(f"{BASE}/refresh").status_code == 401

    # Toda la familia quedó revocada: el token vigente del usuario legítimo ya no sirve.
    assert all(s.revocada_en is not None for s in _sesiones())
    legitimo = TestClient(client.app, base_url="https://testserver")
    legitimo.cookies.set(COOKIE_REFRESH, token_vigente, path="/api/v1/auth")
    assert legitimo.post(f"{BASE}/refresh").status_code == 401


def test_reuso_no_afecta_otras_sesiones_del_usuario(client: TestClient) -> None:
    _registrar(client)
    _login(client)
    token_viejo = client.cookies[COOKIE_REFRESH]
    client.post(f"{BASE}/refresh")

    otro_dispositivo = TestClient(client.app, base_url="https://testserver")
    _login(otro_dispositivo)

    atacante = TestClient(client.app, base_url="https://testserver")
    atacante.cookies.set(COOKIE_REFRESH, token_viejo, path="/api/v1/auth")
    atacante.post(f"{BASE}/refresh")

    assert otro_dispositivo.post(f"{BASE}/refresh").status_code == 200


def test_logout_revoca_la_sesion_actual(client: TestClient) -> None:
    _registrar(client)
    _login(client)
    token = client.cookies[COOKIE_REFRESH]

    respuesta = client.post(f"{BASE}/logout")

    assert respuesta.status_code == 204
    assert COOKIE_REFRESH not in client.cookies
    assert _sesiones()[0].revocada_en is not None
    # El refresh revocado ya no sirve.
    otro = TestClient(client.app, base_url="https://testserver")
    otro.cookies.set(COOKIE_REFRESH, token, path="/api/v1/auth")
    assert otro.post(f"{BASE}/refresh").status_code == 401


def test_logout_sin_sesion_es_idempotente(client: TestClient) -> None:
    assert client.post(f"{BASE}/logout").status_code == 204


def test_refresh_de_usuario_desactivado_devuelve_401(client: TestClient) -> None:
    _registrar(client)
    _login(client)
    with SessionLocal.begin() as db:
        db.scalars(select(Usuario)).one().activo = False
    assert client.post(f"{BASE}/refresh").status_code == 401
