"""Horarios editables desde el panel: horas de una franja, canchas (cupo) y franjas nuevas.

El catálogo lo comparten todos los tests: cada uno deja las cosas como estaban.
"""

import threading
from collections.abc import Callable, Iterator
from typing import Any

import ayudas as h
import pytest
from ayudas import URL
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.db.session import SessionLocal
from app.main import create_app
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
    respuesta = client.patch(url, json={"hora_inicio": "07:00", "hora_fin": "08:30"}, headers=admin)
    assert respuesta.status_code == 200, respuesta.json()
    assert (respuesta.json()["hora_inicio"], respuesta.json()["hora_fin"]) == ("07:00", "08:30")
    oferta = client.get(f"{URL}/oferta").json()
    publica = next(f for f in oferta["franjas"] if f["id"] == franja_senoritas["id"])
    assert (publica["hora_inicio"], publica["hora_fin"]) == ("07:00", "08:30")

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
        # Entre el fin de la mañana (12:30) y el inicio de la tarde (13:30): solo se tocan.
        "hora_inicio": "12:30",
        "hora_fin": "13:30",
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


# --- Una cancha no puede estar en dos franjas a la vez --------------------------------------

Crear = Callable[..., dict[str, Any]]


@pytest.fixture
def crear_franja(client: TestClient, admin: Cabecera) -> Iterator[Crear]:
    """Crea franjas por la API y las borra al terminar (el catálogo es común a los tests)."""
    creadas: list[int] = []

    def crear(
        categoria: str, inicio: str, fin: str, canchas: list[int], sede: str = "Don Bosco"
    ) -> dict[str, Any]:
        base = _franja(client, admin, h.franja_id(sede=sede))
        categoria_id = next(
            f["categoria_id"]
            for f in client.get(f"{ADMIN}/franjas", headers=admin).json()
            if f["categoria"] == categoria
        )
        respuesta = client.post(
            f"{ADMIN}/franjas",
            json={
                "sede_id": base["sede_id"],
                "categoria_id": categoria_id,
                "hora_inicio": inicio,
                "hora_fin": fin,
                "canchas": canchas,
            },
            headers=admin,
        )
        if respuesta.status_code == 201:
            creadas.append(respuesta.json()["id"])
        return {"estado": respuesta.status_code, "cuerpo": respuesta.json()}

    yield crear
    with SessionLocal() as db:
        for franja_id in creadas:
            db.execute(text("DELETE FROM horarios WHERE franja_id = :f"), {"f": franja_id})
            db.execute(text("DELETE FROM franjas WHERE id = :f"), {"f": franja_id})
        db.commit()


def _canchas_don_bosco(client: TestClient, admin: Cabecera) -> list[int]:
    return _canchas(client, admin, _franja(client, admin, h.franja_id())["sede_id"])


def test_crear_una_franja_que_se_cruza_en_la_misma_cancha(
    client: TestClient, admin: Cabecera, crear_franja: Crear
) -> None:
    _, dos, *_ = _canchas_don_bosco(client, admin)
    # Señoritas 13–17 usa las canchas 1 y 2 de 08:00 a 09:30 (LMV y MJS).
    r = crear_franja("Niños 10–12", "09:00", "10:00", [dos])
    assert r["estado"] == 422
    assert r["cuerpo"]["codigo"] == "HORARIO_INVALIDO"
    mensaje = r["cuerpo"]["mensaje"]
    assert "Cancha 2" in mensaje
    assert "lunes, miércoles y viernes" in mensaje
    assert "Señoritas 13–17" in mensaje
    assert "08:00" in mensaje and "09:30" in mensaje


def test_franjas_que_solo_se_tocan_o_con_otras_canchas_no_chocan(
    client: TestClient, admin: Cabecera, crear_franja: Crear
) -> None:
    _, _, tres, cuatro = _canchas_don_bosco(client, admin)
    primeras = _canchas_don_bosco(client, admin)[:2]
    # Termina a las 08:00, justo cuando empieza Señoritas 13–17 en las mismas canchas.
    assert crear_franja("Niños 10–12", "07:00", "08:00", primeras)["estado"] == 201
    # Mismas horas que Señoritas 13–17 pero en las canchas 3 y 4.
    assert crear_franja("Niños 6–9", "08:00", "09:30", [tres, cuatro])["estado"] == 201


def test_cambiar_las_horas_a_un_cruce_se_rechaza_y_no_cambia_nada(
    client: TestClient, admin: Cabecera, franja_senoritas: dict[str, Any]
) -> None:
    url = f"{ADMIN}/franjas/{franja_senoritas['id']}"
    # Niños 6–9 usa las mismas canchas de 09:30 a 11:00.
    respuesta = client.patch(url, json={"hora_fin": "10:00"}, headers=admin)
    assert respuesta.status_code == 422
    assert respuesta.json()["codigo"] == "HORARIO_INVALIDO"
    assert "Niños 6–9" in respuesta.json()["mensaje"]
    despues = _franja(client, admin, franja_senoritas["id"])
    assert (despues["hora_inicio"], despues["hora_fin"]) == ("08:00", "09:30")


def test_cambiar_canchas_a_unas_ocupadas_se_rechaza(
    client: TestClient, admin: Cabecera, crear_franja: Crear
) -> None:
    _, _, tres, cuatro = _canchas_don_bosco(client, admin)
    nueva = crear_franja("Niños 6–9", "08:00", "09:30", [tres, cuatro])["cuerpo"]
    lmv = nueva["horarios"][0]
    uno = _canchas_don_bosco(client, admin)[0]
    respuesta = client.patch(
        f"{ADMIN}/horarios/{lmv['id']}", json={"canchas": [uno, tres]}, headers=admin
    )
    assert respuesta.status_code == 422
    assert "Cancha 1" in respuesta.json()["mensaje"]
    assert _franja(client, admin, nueva["id"])["horarios"][0]["canchas"] == [tres, cuatro]


def test_una_franja_inactiva_no_bloquea_ni_se_valida_hasta_activarla(
    client: TestClient, admin: Cabecera, crear_franja: Crear
) -> None:
    uno, dos, tres, cuatro = _canchas_don_bosco(client, admin)
    nueva = crear_franja("Niños 6–9", "08:00", "09:30", [tres, cuatro])["cuerpo"]
    url = f"{ADMIN}/franjas/{nueva['id']}"
    assert client.patch(url, json={"activa": False}, headers=admin).status_code == 200
    # Inactiva, puede quedar en canchas ocupadas...
    for horario in nueva["horarios"]:
        r = client.patch(
            f"{ADMIN}/horarios/{horario['id']}", json={"canchas": [uno, dos]}, headers=admin
        )
        assert r.status_code == 200, r.json()
    # Pero al activarla choca con Señoritas 13–17.
    activar = client.patch(url, json={"activa": True}, headers=admin)
    assert activar.status_code == 422
    assert "Señoritas 13–17" in activar.json()["mensaje"]
    assert _franja(client, admin, nueva["id"])["activa"] is False


def test_una_franja_inactiva_no_bloquea_a_las_demas(
    client: TestClient, admin: Cabecera, crear_franja: Crear
) -> None:
    # Con la noche (Don Bosco, 18:00-19:30, las 4 canchas) inactiva, se puede usar su hora.
    url = f"{ADMIN}/franjas/{h.franja_id(categoria='Varones y damas mayores')}"
    assert client.patch(url, json={"activa": False}, headers=admin).status_code == 200
    nueva: dict[str, Any] = {}
    try:
        todas = _canchas_don_bosco(client, admin)
        nueva = crear_franja("Niños 10–12", "18:30", "19:00", todas)
        assert nueva["estado"] == 201
    finally:
        # La nueva se apaga antes de reactivar la noche, para que no choquen.
        if nueva.get("estado") == 201:
            client.patch(
                f"{ADMIN}/franjas/{nueva['cuerpo']['id']}", json={"activa": False}, headers=admin
            )
        assert client.patch(url, json={"activa": True}, headers=admin).status_code == 200


def test_los_dias_y_los_horarios_inactivos_cuentan(
    client: TestClient, admin: Cabecera, crear_franja: Crear
) -> None:
    uno, dos, tres, cuatro = _canchas_don_bosco(client, admin)
    senoritas = _franja(client, admin, h.franja_id())
    sen_lmv, sen_mjs = senoritas["horarios"]
    nueva = crear_franja("Niños 6–9", "08:00", "09:30", [tres, cuatro])["cuerpo"]
    lmv, mjs = nueva["horarios"]
    try:
        # Con el MJS de Señoritas apagado, el MJS de la nueva puede usar sus canchas...
        client.patch(f"{ADMIN}/horarios/{sen_mjs['id']}", json={"activo": False}, headers=admin)
        ok = client.patch(
            f"{ADMIN}/horarios/{mjs['id']}", json={"canchas": [uno, dos]}, headers=admin
        )
        assert ok.status_code == 200, ok.json()
        # ...pero el LMV de la nueva no: ese día Señoritas sigue ahí.
        choque = client.patch(
            f"{ADMIN}/horarios/{lmv['id']}", json={"canchas": [uno]}, headers=admin
        )
        assert choque.status_code == 422
        # Activar de nuevo el MJS de Señoritas es el que ahora choca.
        reactivar = client.patch(
            f"{ADMIN}/horarios/{sen_mjs['id']}", json={"activo": True}, headers=admin
        )
        assert reactivar.status_code == 422
        assert "martes, jueves y sábado" in reactivar.json()["mensaje"]
    finally:
        client.patch(
            f"{ADMIN}/horarios/{mjs['id']}", json={"canchas": [tres, cuatro]}, headers=admin
        )
        client.patch(f"{ADMIN}/horarios/{sen_mjs['id']}", json={"activo": True}, headers=admin)
    assert sen_lmv["activo"] is True


def test_dos_altas_simultaneas_que_se_cruzan_dejan_solo_una(
    client: TestClient, admin: Cabecera
) -> None:
    sede = _franja(client, admin, h.franja_id())["sede_id"]
    _, _, tres, cuatro = _canchas_don_bosco(client, admin)
    categorias = {
        f["categoria"]: f["categoria_id"]
        for f in client.get(f"{ADMIN}/franjas", headers=admin).json()
    }
    app = create_app()
    barrera = threading.Barrier(2)
    estados: list[int] = []
    ids: list[int] = []
    candado = threading.Lock()

    def alta(categoria: str, inicio: str, fin: str) -> None:
        cuerpo = {
            "sede_id": sede,
            "categoria_id": categorias[categoria],
            "hora_inicio": inicio,
            "hora_fin": fin,
            "canchas": [tres, cuatro],
        }
        with TestClient(app, base_url="https://testserver") as cliente:
            barrera.wait()
            r = cliente.post(f"{ADMIN}/franjas", json=cuerpo, headers=admin)
        with candado:
            estados.append(r.status_code)
            if r.status_code == 201:
                ids.append(r.json()["id"])

    hilos = [
        threading.Thread(target=alta, args=("Niños 6–9", "20:00", "21:30")),
        threading.Thread(target=alta, args=("Niños 10–12", "21:00", "22:30")),
    ]
    try:
        for hilo in hilos:
            hilo.start()
        for hilo in hilos:
            hilo.join(timeout=60)
        assert sorted(estados) == [201, 422]
    finally:
        with SessionLocal() as db:
            for franja_id in ids:
                db.execute(text("DELETE FROM horarios WHERE franja_id = :f"), {"f": franja_id})
                db.execute(text("DELETE FROM franjas WHERE id = :f"), {"f": franja_id})
            db.commit()


# --- Horas inválidas: 422 con el formato de siempre, no 500 -----------------------------------


@pytest.mark.parametrize("hora", ["25:00", "24:00", "10:75", "10:60", "7:30", "0730", "١٠:٣٠", ""])
def test_horas_fuera_de_rango_o_mal_escritas_se_rechazan(
    client: TestClient, admin: Cabecera, hora: str
) -> None:
    franja = _franja(client, admin, h.franja_id())
    url = f"{ADMIN}/franjas/{franja['id']}"
    for campo in ("hora_inicio", "hora_fin"):
        r = client.patch(url, json={campo: hora}, headers=admin)
        assert r.status_code == 422, (campo, hora, r.text)
        assert r.json()["codigo"] == "DATOS_INVALIDOS"
    nueva = {
        "sede_id": franja["sede_id"],
        "categoria_id": franja["categoria_id"],
        "hora_inicio": hora,
        "hora_fin": "23:59",
        "canchas": franja["horarios"][0]["canchas"],
    }
    r = client.post(f"{ADMIN}/franjas", json=nueva, headers=admin)
    assert r.status_code == 422
    assert r.json()["codigo"] == "DATOS_INVALIDOS"


@pytest.mark.parametrize("hora", ["00:00", "09:05", "23:59"])
def test_los_extremos_validos_siguen_pasando_el_formato(
    client: TestClient, admin: Cabecera, hora: str
) -> None:
    # 422 de dominio (HORARIO_INVALIDO) o 200, pero nunca DATOS_INVALIDOS.
    franja = _franja(client, admin, h.franja_id())
    r = client.patch(f"{ADMIN}/franjas/{franja['id']}", json={"hora_fin": hora}, headers=admin)
    assert r.json().get("codigo") != "DATOS_INVALIDOS"
    client.patch(
        f"{ADMIN}/franjas/{franja['id']}", json={"hora_fin": franja["hora_fin"]}, headers=admin
    )
