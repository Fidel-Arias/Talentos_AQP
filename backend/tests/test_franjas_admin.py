"""Horarios editables desde el panel: horas de una franja, canchas (cupo) y franjas nuevas.

El catálogo lo comparten todos los tests: cada uno deja las cosas como estaban.
"""

from collections.abc import Iterator
from typing import Any

import ayudas as h
import pytest
from ayudas import URL
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.db.session import SessionLocal
from app.modules.auth.models import Rol

ADMIN = f"{URL}/admin"
Cabecera = dict[str, str]


@pytest.fixture
def admin() -> Cabecera:
    return h.usuario(Rol.ADMIN)[1]


def _franja(client: TestClient, admin: Cabecera, franja_id: int) -> dict[str, Any]:
    franjas = client.get(f"{ADMIN}/franjas", headers=admin).json()
    return next(f for f in franjas if f["id"] == franja_id)


def _canchas(client: TestClient, admin: Cabecera, sede_id: int) -> list[int]:
    return [
        c["id"]
        for c in client.get(f"{ADMIN}/canchas", headers=admin).json()
        if c["sede_id"] == sede_id
    ]


@pytest.fixture
def franja_senoritas(client: TestClient, admin: Cabecera) -> Iterator[dict[str, Any]]:
    """La franja de Señoritas en Don Bosco; al terminar vuelve a sus horas y canchas."""
    original = _franja(client, admin, h.franja_id())
    yield original
    client.patch(
        f"{ADMIN}/franjas/{original['id']}",
        json={"hora_inicio": original["hora_inicio"], "hora_fin": original["hora_fin"]},
        headers=admin,
    )
    for horario in original["horarios"]:
        client.patch(
            f"{ADMIN}/horarios/{horario['id']}", json={"canchas": horario["canchas"]}, headers=admin
        )


@pytest.mark.usefixtures("periodo")
def test_lista_cupos_y_canchas_de_cada_horario(client: TestClient, admin: Cabecera) -> None:
    franja = _franja(client, admin, h.franja_id())
    assert franja["categoria"] == "Señoritas 13–17"
    assert [
        (x["dias"]["codigo"], x["cupos"], x["ocupados"], len(x["canchas"]))
        for x in franja["horarios"]
    ] == [
        ("LMV", 30, 0, 2),
        ("MJS", 30, 0, 2),
    ]


@pytest.mark.usefixtures("periodo")
def test_cambiar_las_horas_de_una_franja(
    client: TestClient, admin: Cabecera, franja_senoritas: dict[str, Any]
) -> None:
    url = f"{ADMIN}/franjas/{franja_senoritas['id']}"
    respuesta = client.patch(url, json={"hora_inicio": "08:30", "hora_fin": "10:00"}, headers=admin)
    assert respuesta.status_code == 200, respuesta.json()
    assert (respuesta.json()["hora_inicio"], respuesta.json()["hora_fin"]) == ("08:30", "10:00")
    oferta = client.get(f"{URL}/oferta").json()
    publica = next(f for f in oferta["franjas"] if f["id"] == franja_senoritas["id"])
    assert (publica["hora_inicio"], publica["hora_fin"]) == ("08:30", "10:00")

    al_reves = client.patch(url, json={"hora_inicio": "10:00", "hora_fin": "09:00"}, headers=admin)
    assert al_reves.status_code == 422
    assert al_reves.json()["codigo"] == "HORARIO_INVALIDO"


@pytest.mark.usefixtures("periodo")
def test_cambiar_canchas_cambia_el_cupo(
    client: TestClient, admin: Cabecera, franja_senoritas: dict[str, Any]
) -> None:
    lmv = franja_senoritas["horarios"][0]
    todas = _canchas(client, admin, franja_senoritas["sede_id"])  # Don Bosco: 4 canchas
    respuesta = client.patch(
        f"{ADMIN}/horarios/{lmv['id']}", json={"canchas": todas}, headers=admin
    )
    assert respuesta.status_code == 200, respuesta.json()
    assert respuesta.json()["horarios"][0]["cupos"] == 60

    oferta = client.get(f"{URL}/oferta").json()
    publica = next(f for f in oferta["franjas"] if f["id"] == franja_senoritas["id"])
    assert {x["dias"]["codigo"]: x["cupos_libres"] for x in publica["horarios"]} == {
        "LMV": 60,
        "MJS": 30,
    }


def test_no_baja_el_cupo_por_debajo_de_los_inscritos(
    client: TestClient, admin: Cabecera, periodo: int, franja_senoritas: dict[str, Any]
) -> None:
    lmv = franja_senoritas["horarios"][0]
    h.llenar(periodo, franja_senoritas["id"], 20, "pendiente_examen")
    with SessionLocal() as db:
        db.execute(
            text(
                "UPDATE inscripciones SET horario_id = :horario,"
                " nivel_id = (SELECT id FROM niveles WHERE nombre = 'Avanzado')"
                " WHERE franja_id = :franja"
            ),
            {"horario": lmv["id"], "franja": franja_senoritas["id"]},
        )
        db.commit()
    una = lmv["canchas"][:1]  # 15 cupos para 20 alumnos
    respuesta = client.patch(f"{ADMIN}/horarios/{lmv['id']}", json={"canchas": una}, headers=admin)
    assert respuesta.status_code == 422
    assert "20 alumnos" in respuesta.json()["mensaje"]


@pytest.mark.usefixtures("periodo")
def test_canchas_de_otra_sede_no(
    client: TestClient, admin: Cabecera, franja_senoritas: dict[str, Any]
) -> None:
    sedes = {c["sede_id"] for c in client.get(f"{ADMIN}/canchas", headers=admin).json()}
    otra = next(s for s in sedes if s != franja_senoritas["sede_id"])
    lmv = franja_senoritas["horarios"][0]
    respuesta = client.patch(
        f"{ADMIN}/horarios/{lmv['id']}",
        json={"canchas": _canchas(client, admin, otra)},
        headers=admin,
    )
    assert respuesta.status_code == 422


@pytest.mark.usefixtures("periodo")
def test_crear_una_franja_nueva(client: TestClient, admin: Cabecera) -> None:
    senoritas = _franja(client, admin, h.franja_id())
    cuerpo = {
        "sede_id": senoritas["sede_id"],
        "categoria_id": senoritas["categoria_id"],
        "hora_inicio": "16:00",
        "hora_fin": "17:30",
        "canchas": _canchas(client, admin, senoritas["sede_id"])[:2],
    }
    creada: dict[str, Any] = {}
    try:
        respuesta = client.post(f"{ADMIN}/franjas", json=cuerpo, headers=admin)
        assert respuesta.status_code == 201, respuesta.json()
        creada = respuesta.json()
        assert [(x["dias"]["codigo"], x["cupos"]) for x in creada["horarios"]] == [
            ("LMV", 30),
            ("MJS", 30),
        ]
        oferta = client.get(f"{URL}/oferta").json()
        publica = next(f for f in oferta["franjas"] if f["id"] == creada["id"])
        assert publica["turno"] == "tarde"

        repetida = client.post(f"{ADMIN}/franjas", json=cuerpo, headers=admin)
        assert repetida.status_code == 422
    finally:
        if creada:
            with SessionLocal() as db:
                db.execute(text("DELETE FROM horarios WHERE franja_id = :f"), {"f": creada["id"]})
                db.execute(text("DELETE FROM franjas WHERE id = :f"), {"f": creada["id"]})
                db.commit()


def test_solo_admin(client: TestClient) -> None:
    _, apoderado = h.usuario()
    assert client.get(f"{ADMIN}/canchas", headers=apoderado).status_code == 403
    assert client.post(f"{ADMIN}/franjas", json={}, headers=apoderado).status_code == 403


# --- Categorías (edades) ------------------------------------------------------------------


@pytest.mark.usefixtures("periodo")
def test_cambiar_edades_de_una_categoria(client: TestClient, admin: Cabecera) -> None:
    original = next(
        c
        for c in client.get(f"{ADMIN}/categorias", headers=admin).json()
        if c["nombre"] == "Niños 6–9"
    )
    url = f"{ADMIN}/categorias/{original['id']}"
    cuerpo = {k: original[k] for k in ("nombre", "edad_min", "edad_max", "sexo")}
    try:
        respuesta = client.patch(
            url, json={**cuerpo, "nombre": "Niños 5–9", "edad_min": 5}, headers=admin
        )
        assert respuesta.status_code == 200, respuesta.json()
        sugerencias = client.get(
            f"{URL}/oferta/sugerencias", params={"fecha_nacimiento": "2022-01-01", "sexo": "M"}
        ).json()
        assert [c["nombre"] for c in sugerencias["categorias"]] == ["Niños 5–9"]

        al_reves = client.patch(url, json={**cuerpo, "edad_min": 10, "edad_max": 6}, headers=admin)
        assert al_reves.status_code == 422
    finally:
        client.patch(url, json=cuerpo, headers=admin)


@pytest.mark.usefixtures("periodo")
def test_crear_categoria_y_nombre_repetido(client: TestClient, admin: Cabecera) -> None:
    cuerpo = {"nombre": "Prueba 20–30", "edad_min": 20, "edad_max": 30, "sexo": "F"}
    respuesta = client.post(f"{ADMIN}/categorias", json=cuerpo, headers=admin)
    try:
        assert respuesta.status_code == 201, respuesta.json()
        assert client.post(f"{ADMIN}/categorias", json=cuerpo, headers=admin).status_code == 422
    finally:
        with SessionLocal() as db:
            db.execute(text("DELETE FROM categorias WHERE nombre = 'Prueba 20–30'"))
            db.commit()
