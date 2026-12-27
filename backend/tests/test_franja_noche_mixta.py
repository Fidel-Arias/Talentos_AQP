"""VG-38: la noche admite varones de cualquier edad y damas desde 18, con el mismo cupo.

La categoría de la noche (Don Bosco, 18:00-19:30) es "Varones y damas mayores": mixta, con
``edad_min_femenino`` = 18. La edad decide si se inscribe el apoderado o el propio alumno.
"""

from pathlib import Path
from typing import Any

import ayudas as h
import pytest
from alembic.config import Config
from ayudas import URL
from fastapi.testclient import TestClient
from sqlalchemy import inspect, text

from alembic import command
from app.db.session import SessionLocal, engine
from app.modules.auth.models import Rol
from app.modules.inscripciones import consentimiento
from app.modules.inscripciones.models import Categoria
from app.modules.inscripciones.models.enums import Sexo
from app.modules.inscripciones.service import admite

NOCHE = "Varones y damas mayores"
ADMIN = f"{URL}/admin"
_BACKEND = Path(__file__).resolve().parent.parent


def _noche() -> Categoria:
    return Categoria(nombre=NOCHE, edad_min=6, edad_max=99, sexo=None, edad_min_femenino=18)


@pytest.mark.parametrize(
    ("edad", "sexo", "admitido"),
    [
        (17, Sexo.FEMENINO, False),
        (18, Sexo.FEMENINO, True),
        (40, Sexo.FEMENINO, True),
        (6, Sexo.MASCULINO, True),
        (12, Sexo.MASCULINO, True),
        (20, Sexo.MASCULINO, True),
        (5, Sexo.MASCULINO, False),  # por debajo de edad_min, para todos
    ],
)
def test_admite_en_la_noche(edad: int, sexo: Sexo, admitido: bool) -> None:
    assert admite(_noche(), edad, sexo) is admitido


def test_sin_edad_min_femenino_la_regla_es_la_de_siempre() -> None:
    ninos = Categoria(nombre="Niños 6–9", edad_min=6, edad_max=9, sexo=None)
    assert admite(ninos, 7, Sexo.FEMENINO)
    assert admite(ninos, 7, Sexo.MASCULINO)


# --- Inscripción ----------------------------------------------------------------------------


def _titular(cuerpo: dict[str, Any]) -> dict[str, Any]:
    cuerpo["consentimiento"] = {
        **cuerpo["consentimiento"],
        "parentesco": "titular",
        "version": consentimiento.VERSION_ADULTO,
    }
    return cuerpo


def _inscribir(client: TestClient, alumno: dict[str, str], titular: bool) -> Any:
    cuerpo = h.cuerpo(franja_id=h.franja_id(categoria=NOCHE), alumno=alumno)
    return client.post(URL, json=_titular(cuerpo) if titular else cuerpo, headers=h.usuario()[1])


@pytest.mark.usefixtures("periodo")
def test_una_mujer_de_17_no_entra_y_una_de_18_si(client: TestClient) -> None:
    # Edades a la fecha de corte (01/03/2027).
    de_17 = _inscribir(client, {"fecha_nacimiento": "2009-03-02", "sexo": "F"}, titular=False)
    assert de_17.status_code == 422
    assert de_17.json()["codigo"] == "CATEGORIA_INCOMPATIBLE"

    de_18 = _inscribir(
        client, {"fecha_nacimiento": "2009-03-01", "sexo": "F", "dni": "71234599"}, titular=True
    )
    assert de_18.status_code == 201, de_18.json()
    assert de_18.json()["categoria"] == NOCHE


@pytest.mark.usefixtures("periodo")
def test_un_varon_de_12_con_apoderado_y_uno_de_20_como_titular(client: TestClient) -> None:
    nino = {"fecha_nacimiento": "2014-06-01", "sexo": "M", "dni": "71234561"}
    # Menor de edad: no puede inscribirse él mismo.
    assert _inscribir(client, nino, titular=True).json()["codigo"] == (
        "CONSENTIMIENTO_NO_CORRESPONDE"
    )
    respuesta = _inscribir(client, nino, titular=False)
    assert respuesta.status_code == 201, respuesta.json()

    adulto = {"fecha_nacimiento": "2006-06-01", "sexo": "M", "dni": "71234562"}
    assert _inscribir(client, adulto, titular=False).json()["codigo"] == (
        "CONSENTIMIENTO_NO_CORRESPONDE"
    )
    respuesta = _inscribir(client, adulto, titular=True)
    assert respuesta.status_code == 201, respuesta.json()

    with SessionLocal() as db:
        parentescos = db.execute(
            text(
                "SELECT a.dni, c.parentesco FROM consentimientos c"
                " JOIN alumnos a ON a.id = c.alumno_id"
            )
        ).all()
    assert sorted(map(tuple, parentescos)) == [("71234561", "madre"), ("71234562", "titular")]


@pytest.mark.usefixtures("periodo")
def test_varones_y_damas_comparten_el_cupo(client: TestClient) -> None:
    franja = h.franja_id(categoria=NOCHE)

    def cupos() -> tuple[int, dict[str, int]]:
        datos = next(f for f in client.get(f"{URL}/oferta").json()["franjas"] if f["id"] == franja)
        por_dias = {x["dias"]["codigo"]: x["cupos_libres"] for x in datos["horarios"]}
        return datos["cupos_libres"], por_dias

    total, por_dias = cupos()
    varon = {"fecha_nacimiento": "2014-06-01", "sexo": "M", "dni": "71234571"}
    dama = {"fecha_nacimiento": "1999-06-01", "sexo": "F", "dni": "71234572"}
    assert _inscribir(client, varon, titular=False).status_code == 201
    assert _inscribir(client, dama, titular=True).status_code == 201

    # El nivel por defecto (Básico) entrena M-J-S: los dos restan del mismo horario.
    assert cupos() == (total - 2, {**por_dias, "MJS": por_dias["MJS"] - 2})
    with SessionLocal() as db:
        horarios = db.scalars(text("SELECT DISTINCT horario_id FROM inscripciones")).all()
    assert len(horarios) == 1


# --- Panel ----------------------------------------------------------------------------------


@pytest.fixture
def categoria_noche(client: TestClient) -> dict[str, Any]:
    admin = h.usuario(Rol.ADMIN)[1]
    categoria: dict[str, Any] = next(
        c for c in client.get(f"{ADMIN}/categorias", headers=admin).json() if c["nombre"] == NOCHE
    )
    return {"admin": admin, **categoria}


def test_el_admin_ve_y_guarda_edad_min_femenino(
    client: TestClient, categoria_noche: dict[str, Any]
) -> None:
    admin = categoria_noche.pop("admin")
    assert categoria_noche["edad_min_femenino"] == 18
    url = f"{ADMIN}/categorias/{categoria_noche['id']}"
    cuerpo = {k: v for k, v in categoria_noche.items() if k != "id"}
    try:
        respuesta = client.patch(url, json={**cuerpo, "edad_min_femenino": 21}, headers=admin)
        assert respuesta.status_code == 200, respuesta.json()
        assert respuesta.json()["edad_min_femenino"] == 21
    finally:
        assert client.patch(url, json=cuerpo, headers=admin).status_code == 200


@pytest.mark.parametrize("edad_min_femenino", [5, 2, 100])
def test_el_admin_no_guarda_edad_min_femenino_invalida(
    client: TestClient, categoria_noche: dict[str, Any], edad_min_femenino: int
) -> None:
    # 5 < edad_min (6); 2 y 100 fuera de 3–99.
    admin = categoria_noche.pop("admin")
    url = f"{ADMIN}/categorias/{categoria_noche['id']}"
    cuerpo = {k: v for k, v in categoria_noche.items() if k != "id"}
    respuesta = client.patch(
        url, json={**cuerpo, "edad_min_femenino": edad_min_femenino}, headers=admin
    )
    assert respuesta.status_code == 422


def test_el_admin_crea_una_categoria_con_edad_min_femenino_menor_y_recibe_422(
    client: TestClient,
) -> None:
    admin = h.usuario(Rol.ADMIN)[1]
    cuerpo = {"nombre": "Prueba mixta", "edad_min": 10, "edad_max": 20, "edad_min_femenino": 9}
    assert client.post(f"{ADMIN}/categorias", json=cuerpo, headers=admin).status_code == 422


# --- Migración ------------------------------------------------------------------------------


def _columnas_de_categorias() -> set[str]:
    return {c["name"] for c in inspect(engine).get_columns("categorias")}


def _categoria_noche() -> tuple[Any, ...] | None:
    with SessionLocal() as db:
        fila = db.execute(
            text(
                "SELECT nombre, edad_min, edad_max, sexo FROM categorias"
                " WHERE nombre IN ('Varones 18+', :noche)"
            ),
            {"noche": NOCHE},
        ).one_or_none()
    return None if fila is None else tuple(fila)


def test_la_migracion_sube_y_baja() -> None:
    config = Config(str(_BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(_BACKEND / "alembic"))
    engine.dispose()  # sin conexiones abiertas que bloqueen el ALTER TABLE
    try:
        command.downgrade(config, "e7b1c4d9a2f6")  # la anterior a fed33b58f06b
        assert "edad_min_femenino" not in _columnas_de_categorias()
        assert _categoria_noche() == ("Varones 18+", 18, 99, "M")
    finally:
        command.upgrade(config, "head")
    assert "edad_min_femenino" in _columnas_de_categorias()
    assert _categoria_noche() == (NOCHE, 6, 99, None)
