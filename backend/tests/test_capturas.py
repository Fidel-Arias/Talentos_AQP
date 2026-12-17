"""Captura del pago subida por el apoderado (cambio C-17): validación, permisos y panel."""

import io
from datetime import UTC, datetime, timedelta
from typing import Any

import ayudas as h
import pytest
from ayudas import URL
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import text

from app.db.session import SessionLocal
from app.modules.auth.models import Rol
from app.modules.inscripciones.service import hoy_en_lima

ADMIN = f"{URL}/admin"
Cabecera = dict[str, str]


def _imagen(formato: str = "JPEG", color: str = "purple", exif: bool = False) -> bytes:
    salida = io.BytesIO()
    imagen = Image.new("RGB", (60, 120), color)
    extra: dict[str, Any] = {}
    if exif:
        datos = Image.Exif()
        datos[0x010F] = "MarcaDelCelular"  # Make
        extra["exif"] = datos
    imagen.save(salida, formato, **extra)
    return salida.getvalue()


def _inscribir(client: TestClient, dni: str = "71234512") -> tuple[dict[str, Any], Cabecera]:
    _, cabecera = h.usuario()
    respuesta = client.post(URL, json=h.cuerpo(alumno={"dni": dni}), headers=cabecera)
    assert respuesta.status_code == 201, respuesta.json()
    return dict(respuesta.json()), cabecera


def _subir(
    client: TestClient, inscripcion_id: int, cabecera: Cabecera, datos: bytes | None = None
) -> Any:
    return client.post(
        f"{URL}/{inscripcion_id}/capturas",
        content=_imagen() if datos is None else datos,
        headers={**cabecera, "Content-Type": "image/jpeg"},
    )


@pytest.mark.usefixtures("periodo")
def test_el_apoderado_sube_la_captura_y_el_admin_la_ve(client: TestClient) -> None:
    inscripcion, cabecera = _inscribir(client)

    respuesta = _subir(client, inscripcion["id"], cabecera)

    assert respuesta.status_code == 201, respuesta.json()
    cuerpo = respuesta.json()
    assert cuerpo["estado"] == "pendiente_pago"  # el flujo no cambia
    assert len(cuerpo["capturas"]) == 1
    captura_id = cuerpo["capturas"][0]["id"]

    _, admin = h.usuario(Rol.ADMIN)
    detalle = client.get(f"{ADMIN}/inscripciones/{inscripcion['id']}", headers=admin).json()
    assert detalle["capturas"] == [cuerpo["capturas"][0] | {"repetida": False}]
    imagen = client.get(
        f"{ADMIN}/inscripciones/{inscripcion['id']}/capturas/{captura_id}", headers=admin
    )
    assert imagen.status_code == 200
    assert imagen.headers["content-type"] == "image/webp"  # siempre se guarda en WebP
    assert imagen.headers["cache-control"] == "no-store"
    assert imagen.headers["x-content-type-options"] == "nosniff"
    assert "sandbox" in imagen.headers["content-security-policy"]
    Image.open(io.BytesIO(imagen.content)).verify()

    propia = client.get(f"{URL}/{inscripcion['id']}/capturas/{captura_id}", headers=cabecera)
    assert propia.status_code == 200
    assert client.get(URL, headers=cabecera).json()[0]["capturas"][0]["id"] == captura_id


@pytest.mark.usefixtures("periodo")
def test_la_captura_se_guarda_sin_metadatos(client: TestClient) -> None:
    inscripcion, cabecera = _inscribir(client)
    con_exif = _imagen(exif=True)
    assert Image.open(io.BytesIO(con_exif)).getexif()  # la original sí los trae

    captura_id = _subir(client, inscripcion["id"], cabecera, con_exif).json()["capturas"][0]["id"]

    guardada = client.get(f"{URL}/{inscripcion['id']}/capturas/{captura_id}", headers=cabecera)
    assert not Image.open(io.BytesIO(guardada.content)).getexif()


@pytest.mark.usefixtures("periodo")
@pytest.mark.parametrize(
    "datos",
    [
        b"%PDF-1.7 no es una imagen",
        b"<svg xmlns='http://www.w3.org/2000/svg'></svg>",
        b"\xff\xd8\xff" + b"basura que no es un JPEG",
        b"",
    ],
    ids=["pdf", "svg", "jpeg-roto", "vacio"],
)
def test_rechaza_lo_que_no_es_una_imagen(client: TestClient, datos: bytes) -> None:
    inscripcion, cabecera = _inscribir(client)

    respuesta = _subir(client, inscripcion["id"], cabecera, datos)

    assert respuesta.status_code == 422
    assert respuesta.json()["codigo"] == "CAPTURA_INVALIDA"


@pytest.mark.usefixtures("periodo")
def test_rechaza_mas_de_5_mb(client: TestClient) -> None:
    inscripcion, cabecera = _inscribir(client)

    respuesta = _subir(client, inscripcion["id"], cabecera, _imagen() + b"\0" * (5 * 1024 * 1024))

    assert respuesta.status_code == 422
    assert respuesta.json()["codigo"] == "CAPTURA_INVALIDA"


@pytest.mark.usefixtures("periodo")
def test_acepta_png_y_webp_y_guarda_todo_en_webp_reducido(client: TestClient) -> None:
    inscripcion, cabecera = _inscribir(client)
    grande = io.BytesIO()
    Image.new("RGBA", (2000, 4000), "teal").save(grande, "PNG")

    for datos in (grande.getvalue(), _imagen("WEBP")):
        cuerpo = _subir(client, inscripcion["id"], cabecera, datos).json()
        captura_id = cuerpo["capturas"][-1]["id"]
        imagen = client.get(f"{URL}/{inscripcion['id']}/capturas/{captura_id}", headers=cabecera)
        assert imagen.headers["content-type"] == "image/webp"
        assert max(Image.open(io.BytesIO(imagen.content)).size) <= 1600


@pytest.mark.usefixtures("periodo")
def test_otro_apoderado_no_sube_ni_ve_la_captura(client: TestClient) -> None:
    inscripcion, cabecera = _inscribir(client)
    captura_id = _subir(client, inscripcion["id"], cabecera).json()["capturas"][0]["id"]
    _, otro = h.usuario()

    assert _subir(client, inscripcion["id"], otro).status_code == 404
    ajena = client.get(f"{URL}/{inscripcion['id']}/capturas/{captura_id}", headers=otro)
    assert ajena.status_code == 404


@pytest.mark.usefixtures("periodo")
def test_maximo_tres_capturas(client: TestClient) -> None:
    inscripcion, cabecera = _inscribir(client)
    for color in ("red", "green", "blue"):
        assert _subir(client, inscripcion["id"], cabecera, _imagen(color=color)).status_code == 201

    respuesta = _subir(client, inscripcion["id"], cabecera)

    assert respuesta.status_code == 409
    assert respuesta.json()["codigo"] == "LIMITE_CAPTURAS"


def _vence(inscripcion_id: int, minutos: int) -> None:
    with SessionLocal() as db:
        db.execute(
            text(
                "UPDATE inscripciones SET reserva_expira_en ="
                " now() + make_interval(mins => :m) WHERE id = :i"
            ),
            {"m": minutos, "i": inscripcion_id},
        )
        db.commit()


@pytest.mark.usefixtures("periodo")
def test_la_primera_captura_guarda_el_cupo_mientras_se_revisa(client: TestClient) -> None:
    """C-19: quien paga a última hora no pierde el cupo porque la academia revise al día
    siguiente. El periodo de prueba da 30 minutos para revisar."""
    inscripcion, cabecera = _inscribir(client)
    _vence(inscripcion["id"], 5)

    primera = _subir(client, inscripcion["id"], cabecera).json()
    faltan = datetime.fromisoformat(primera["reserva_expira_en"]) - datetime.now(UTC)
    assert timedelta(minutes=29) < faltan <= timedelta(minutes=30)

    # Otra captura no la alarga más.
    _vence(inscripcion["id"], 5)
    segunda = _subir(client, inscripcion["id"], cabecera, _imagen(color="red")).json()
    faltan = datetime.fromisoformat(segunda["reserva_expira_en"]) - datetime.now(UTC)
    assert faltan <= timedelta(minutes=5)


@pytest.mark.usefixtures("periodo")
def test_la_captura_nunca_acorta_ni_revive_la_reserva(client: TestClient) -> None:
    inscripcion, cabecera = _inscribir(client)
    _vence(inscripcion["id"], 600)
    larga = _subir(client, inscripcion["id"], cabecera).json()
    faltan = datetime.fromisoformat(larga["reserva_expira_en"]) - datetime.now(UTC)
    assert faltan > timedelta(minutes=590)

    tarde, otra = _inscribir(client, dni="71234513")
    _vence(tarde["id"], -1)
    assert _subir(client, tarde["id"], otra).json()["estado"] == "vencida"


@pytest.mark.usefixtures("periodo")
def test_con_la_reserva_vencida_se_puede_subir(client: TestClient) -> None:
    inscripcion, cabecera = _inscribir(client)
    h.vencer(inscripcion["id"])

    respuesta = _subir(client, inscripcion["id"], cabecera)

    assert respuesta.status_code == 201
    assert respuesta.json()["estado"] == "vencida"


@pytest.mark.usefixtures("periodo")
def test_con_el_pago_registrado_ya_no_se_sube(client: TestClient) -> None:
    inscripcion, cabecera = _inscribir(client)
    _, admin = h.usuario(Rol.ADMIN)
    pago = {
        "medio": "yape_directo",
        "numero_operacion": "12345678",
        "fecha_operacion": hoy_en_lima().isoformat(),
        "monto_centimos": 21000,
    }
    url_pago = f"{ADMIN}/inscripciones/{inscripcion['id']}/pago-manual"
    assert client.post(url_pago, json=pago, headers=admin).status_code == 200

    respuesta = _subir(client, inscripcion["id"], cabecera)

    assert respuesta.status_code == 409
    assert respuesta.json()["codigo"] == "ESTADO_NO_PERMITE"


@pytest.mark.usefixtures("periodo")
def test_el_panel_filtra_y_marca_capturas_repetidas(client: TestClient) -> None:
    primera, cabecera1 = _inscribir(client, "71234512")
    segunda, cabecera2 = _inscribir(client, "71234513")
    _inscribir(client, "71234514")  # sin captura
    misma = _imagen()
    _subir(client, primera["id"], cabecera1, misma)
    _subir(client, segunda["id"], cabecera2, misma)
    _, admin = h.usuario(Rol.ADMIN)

    pagina = client.get(f"{ADMIN}/inscripciones?con_captura=true", headers=admin).json()

    assert pagina["total"] == 2
    assert {i["id"] for i in pagina["items"]} == {primera["id"], segunda["id"]}
    assert all(i["capturas"][0]["repetida"] for i in pagina["items"])
    # El apoderado nunca ve la marca de repetida.
    propia = client.get(f"{URL}/{primera['id']}", headers=cabecera1).json()
    assert propia["capturas"][0]["repetida"] is False


# --- VG-35: orden de revisión y contador del panel ------------------------------------------


def _fijar_subida(inscripcion_id: int, hace_minutos: int) -> None:
    """Fecha de subida explícita: el orden no depende de la velocidad de la prueba."""
    with SessionLocal() as db:
        db.execute(
            text(
                "UPDATE capturas_pago SET subida_en = now() - make_interval(mins => :m)"
                " WHERE inscripcion_id = :id"
            ),
            {"m": hace_minutos, "id": inscripcion_id},
        )
        db.commit()


@pytest.mark.usefixtures("periodo")
def test_con_captura_ordena_por_la_primera_captura_mas_antigua(client: TestClient) -> None:
    a, cabecera_a = _inscribir(client, "71234521")
    b, cabecera_b = _inscribir(client, "71234522")
    c, cabecera_c = _inscribir(client, "71234523")
    for inscripcion, cabecera, color in ((a, cabecera_a, "red"), (b, cabecera_b, "blue")):
        _subir(client, inscripcion["id"], cabecera, _imagen(color=color))
    _subir(client, c["id"], cabecera_c, _imagen(color="green"))
    # B subió primero (hace 30 min), luego A (20) y al final C (10).
    _fijar_subida(b["id"], 30)
    _fijar_subida(a["id"], 20)
    _fijar_subida(c["id"], 10)
    # Una segunda captura de B, más nueva, no cambia su lugar: cuenta la primera.
    _subir(client, b["id"], cabecera_b, _imagen(color="yellow"))
    _, admin = h.usuario(Rol.ADMIN)

    con_captura = client.get(f"{ADMIN}/inscripciones?con_captura=true", headers=admin).json()
    assert [i["id"] for i in con_captura["items"]] == [b["id"], a["id"], c["id"]]
    # Sin el filtro, el orden de siempre: de la inscripción más nueva a la más vieja.
    todas = client.get(f"{ADMIN}/inscripciones", headers=admin).json()
    assert [i["id"] for i in todas["items"]] == [c["id"], b["id"], a["id"]]


@pytest.mark.usefixtures("periodo")
def test_contador_de_capturas_por_revisar(client: TestClient) -> None:
    _, admin = h.usuario(Rol.ADMIN)
    url = f"{ADMIN}/inscripciones/capturas-pendientes"
    assert client.get(url, headers=admin).json() == {"total": 0}

    con_captura, cabecera = _inscribir(client, "71234531")
    _subir(client, con_captura["id"], cabecera)
    _inscribir(client, "71234532")  # sin captura: no cuenta
    assert client.get(url, headers=admin).json() == {"total": 1}

    # Al registrar el pago deja de estar por revisar.
    pago = {
        "medio": "yape_directo",
        "numero_operacion": "87654321",
        "fecha_operacion": hoy_en_lima().isoformat(),
        "monto_centimos": 21000,
    }
    url_pago = f"{ADMIN}/inscripciones/{con_captura['id']}/pago-manual"
    assert client.post(url_pago, json=pago, headers=admin).status_code == 200
    assert client.get(url, headers=admin).json() == {"total": 0}


def test_contador_sin_periodo(client: TestClient) -> None:
    _, admin = h.usuario(Rol.ADMIN)
    url = f"{ADMIN}/inscripciones/capturas-pendientes"
    assert client.get(url, headers=admin).json() == {"total": 0}


def test_contador_solo_para_admin(client: TestClient) -> None:
    url = f"{ADMIN}/inscripciones/capturas-pendientes"
    assert client.get(url, headers=h.usuario()[1]).status_code == 403  # apoderado
    assert client.get(url).status_code == 401
