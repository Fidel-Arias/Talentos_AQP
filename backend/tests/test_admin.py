"""Panel admin mínimo (VG-11): inscritos, pago manual, anulación, horario, tarifas y franjas."""

import io
import zipfile
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from typing import Any

import ayudas as h
import pytest
from ayudas import CAPACIDAD, CAPACIDAD_DIAS, URL
from fastapi.testclient import TestClient
from pypdf import PdfReader
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from sqlalchemy import select, text

from app.db.session import SessionLocal
from app.main import create_app
from app.modules.auth.models import Rol
from app.modules.inscripciones.models import Pago
from app.modules.inscripciones.reporte_admin import DatosReporte, FilaReporte, _estilos, _tabla
from app.modules.inscripciones.service import hoy_en_lima

ADMIN = f"{URL}/admin"
Cabecera = dict[str, str]


@pytest.fixture
def admin() -> tuple[int, Cabecera]:
    return h.usuario(Rol.ADMIN)


def _inscribir(client: TestClient, dni: str = "71234512", **cambios: Any) -> dict[str, Any]:
    """Una inscripción en pendiente_pago de un apoderado nuevo."""
    _, cabecera = h.usuario()
    cuerpo = h.cuerpo(alumno={"dni": dni, **cambios.pop("alumno", {})}, **cambios)
    respuesta = client.post(URL, json=cuerpo, headers=cabecera)
    assert respuesta.status_code == 201, respuesta.json()
    return dict(respuesta.json())


def _pago(numero: str = "12345678", **cambios: Any) -> dict[str, Any]:
    return {
        "medio": "yape_directo",
        "numero_operacion": numero,
        "fecha_operacion": hoy_en_lima().isoformat(),
        "monto_centimos": 21000,
        **cambios,
    }


def _cupos(client: TestClient, franja_id: int, dias: str = "MJS") -> int:
    """Cupos libres de un grupo de días (M-J-S: el de Básico, el nivel de ``_inscribir``)."""
    franjas = client.get(f"{URL}/oferta").json()["franjas"]
    franja = next(f for f in franjas if f["id"] == franja_id)
    return int(next(x["cupos_libres"] for x in franja["horarios"] if x["dias"]["codigo"] == dias))


# --- Acceso -------------------------------------------------------------------------------


def _rutas_admin() -> list[tuple[str, str]]:
    """Todas las operaciones bajo /admin, según el OpenAPI de la app."""
    rutas = []
    for ruta, operaciones in create_app().openapi()["paths"].items():
        if ruta.startswith(ADMIN):
            concreta = ruta.replace("{inscripcion_id}", "1").replace("{franja_id}", "1")
            rutas += [(metodo.upper(), concreta) for metodo in operaciones]
    return sorted(rutas)


def test_hay_rutas_admin() -> None:
    # Incluye archivo de historial, captura, contador de capturas y reportes Excel/PDF.
    assert len(_rutas_admin()) == 24


@pytest.mark.usefixtures("periodo")
def test_registro_admin_incompleto_reserva_cupo_y_paga(
    client: TestClient, admin: tuple[int, Cabecera]
) -> None:
    respuesta = client.post(
        f"{ADMIN}/inscripciones",
        headers=admin[1],
        json={
            "incompleta": True,
            "inscripcion": {
                "alumno": {"nombres": "Alumno pendiente"},
                "franja_id": h.franja_id(),
                "nivel_id": h.nivel_id(),
                "plan": "mensual",
                "talla_uniforme": None,
            },
            "resultado": "pagada",
            "pago": _pago(),
        },
    )

    assert respuesta.status_code == 201, respuesta.json()
    datos = respuesta.json()
    assert datos["alumno"]["nombres"] == "Alumno pendiente"
    assert datos["alumno"]["apellidos"] is None
    assert datos["estado"] == "pendiente_examen"
    assert datos["nivel"] == "Básico"
    assert datos["pago"]["estado"] == "aprobado"
    assert datos["apoderado"]["nombres"] == "Pendiente"


def test_registro_admin_incompleto_rechaza_todos_los_datos_vacios(
    client: TestClient, admin: tuple[int, Cabecera]
) -> None:
    respuesta = client.post(
        f"{ADMIN}/inscripciones",
        headers=admin[1],
        json={
            "incompleta": True,
            "inscripcion": {
                "alumno": {},
                "franja_id": h.franja_id(),
                "nivel_id": h.nivel_id(),
                "plan": "mensual",
                "talla_uniforme": None,
            },
            "resultado": "pagada",
            "pago": _pago(),
        },
    )

    assert respuesta.status_code == 422


@pytest.mark.usefixtures("periodo")
def test_registro_incompleto_se_puede_completar(
    client: TestClient, admin: tuple[int, Cabecera]
) -> None:
    creada = client.post(
        f"{ADMIN}/inscripciones",
        headers=admin[1],
        json={
            "incompleta": True,
            "inscripcion": {
                "alumno": {"nombres": "Alumno pendiente"},
                "franja_id": h.franja_id(),
                "nivel_id": h.nivel_id(),
                "plan": "mensual",
                "talla_uniforme": None,
            },
            "resultado": "pagada",
            "pago": _pago(),
        },
    ).json()

    respuesta = client.patch(
        f"{ADMIN}/inscripciones/{creada['id']}/datos",
        headers=admin[1],
        json={
            "alumno": {
                "apellidos": "Completo",
                "dni": "71234599",
                "fecha_nacimiento": "2010-05-10",
                "sexo": "M",
            },
            "apoderado": {
                "nombres": "Rosa",
                "apellidos": "Quispe",
                "correo": "rosa-completa@example.com",
                "telefono": "987654321",
            },
        },
    )

    assert respuesta.status_code == 200, respuesta.json()
    datos = respuesta.json()
    assert datos["alumno"]["apellidos"] == "Completo"
    assert datos["alumno"]["dni_enmascarado"] == "7•••••99"
    assert datos["apoderado"]["correo"] == "rosa-completa@example.com"


@pytest.mark.parametrize(("metodo", "ruta"), _rutas_admin())
def test_un_apoderado_recibe_403_en_todo_admin(client: TestClient, metodo: str, ruta: str) -> None:
    _, apoderado = h.usuario()
    respuesta = client.request(metodo, ruta, json={}, headers=apoderado)
    assert respuesta.status_code == 403
    assert respuesta.json()["codigo"] == "NO_AUTORIZADO"
    assert client.request(metodo, ruta, json={}).status_code == 401


# --- Listado ------------------------------------------------------------------------------


@pytest.mark.usefixtures("periodo")
def test_listado_con_filtros(client: TestClient, admin: tuple[int, Cabecera]) -> None:
    _, cabecera = admin
    don_bosco = _inscribir(client, "71234512")
    cayma = _inscribir(client, "71234513", franja_id=h.franja_id(sede="Cayma"))

    pagina = client.get(f"{ADMIN}/inscripciones", headers=cabecera).json()
    assert pagina["total"] == 2
    assert [i["id"] for i in pagina["items"]] == [cayma["id"], don_bosco["id"]]
    item = pagina["items"][1]
    assert item["apoderado"] == {
        "nombres": "Rosa",
        "apellidos": "Quispe",
        "correo": item["apoderado"]["correo"],
        "telefono": None,
    }
    assert item["pago"] is None
    assert item["alumno"]["dni_enmascarado"] == "7•••••12"

    sede_cayma = client.get(f"{URL}/oferta").json()["sedes"][1]["id"]
    por_sede = client.get(
        f"{ADMIN}/inscripciones", params={"sede_id": sede_cayma}, headers=cabecera
    ).json()
    assert [i["id"] for i in por_sede["items"]] == [cayma["id"]]

    por_franja = client.get(
        f"{ADMIN}/inscripciones", params={"franja_id": h.franja_id()}, headers=cabecera
    ).json()
    assert [i["id"] for i in por_franja["items"]] == [don_bosco["id"]]

    # Una reserva expirada se filtra como vencida, aunque la limpieza aún no la marcó.
    h.vencer(don_bosco["id"])
    vencidas = client.get(
        f"{ADMIN}/inscripciones", params={"estado": "vencida"}, headers=cabecera
    ).json()
    pendientes = client.get(
        f"{ADMIN}/inscripciones", params={"estado": "pendiente_pago"}, headers=cabecera
    ).json()
    assert [i["id"] for i in vencidas["items"]] == [don_bosco["id"]]
    assert [i["id"] for i in pendientes["items"]] == [cayma["id"]]

    segunda = client.get(
        f"{ADMIN}/inscripciones", params={"por_pagina": 1, "pagina": 2}, headers=cabecera
    ).json()
    assert (segunda["total"], [i["id"] for i in segunda["items"]]) == (2, [don_bosco["id"]])


def test_listado_sin_periodo(client: TestClient, admin: tuple[int, Cabecera]) -> None:
    pagina = client.get(f"{ADMIN}/inscripciones", headers=admin[1]).json()
    assert (pagina["total"], pagina["items"]) == (0, [])


@pytest.mark.usefixtures("periodo")
def test_archivar_reserva_vencida_la_oculta_y_conserva_el_registro(
    client: TestClient, admin: tuple[int, Cabecera]
) -> None:
    inscripcion = _inscribir(client)
    h.vencer(inscripcion["id"])

    respuesta = client.post(
        f"{ADMIN}/inscripciones/{inscripcion['id']}/archivar",
        json={"motivo": "reserva_vencida"},
        headers=admin[1],
    )

    assert respuesta.status_code == 200, respuesta.json()
    assert respuesta.json()["estado"] == "anulada"
    normal = client.get(f"{ADMIN}/inscripciones", headers=admin[1]).json()
    archivadas = client.get(
        f"{ADMIN}/inscripciones", params={"incluir_anuladas": True}, headers=admin[1]
    ).json()
    assert normal["items"] == []
    assert [item["id"] for item in archivadas["items"]] == [inscripcion["id"]]


@pytest.mark.usefixtures("periodo")
def test_no_archiva_inscripcion_con_pago_rechazado_en_historial(
    client: TestClient, admin: tuple[int, Cabecera]
) -> None:
    inscripcion = _inscribir(client)
    with SessionLocal() as db:
        db.add(
            Pago(
                inscripcion_id=inscripcion["id"],
                medio="yape_pasarela",
                monto_centimos=21000,
                estado="rechazado",
            )
        )
        db.commit()

    respuesta = client.post(
        f"{ADMIN}/inscripciones/{inscripcion['id']}/archivar",
        json={"motivo": "matricula_duplicada"},
        headers=admin[1],
    )

    assert respuesta.status_code == 409
    assert respuesta.json()["codigo"] == "ESTADO_NO_PERMITE"


# --- Pago manual --------------------------------------------------------------------------


@pytest.mark.usefixtures("periodo")
def test_pago_manual_correcto(client: TestClient, admin: tuple[int, Cabecera]) -> None:
    admin_id, cabecera = admin
    inscripcion = _inscribir(client)

    respuesta = client.post(
        f"{ADMIN}/inscripciones/{inscripcion['id']}/pago-manual", json=_pago(), headers=cabecera
    )

    assert respuesta.status_code == 200, respuesta.json()
    datos = respuesta.json()
    assert datos["estado"] == "pendiente_examen"
    assert datos["pago"] == {
        "medio": "yape_directo",
        "estado": "aprobado",
        "monto_confirmado_centimos": 21000,
        "numero_operacion": "12345678",
        "fecha_operacion": hoy_en_lima().isoformat(),
        "aprobado_en": datos["pago"]["aprobado_en"],
        "mp_payment_id": None,
        "motivo_devolucion": None,
    }
    assert datos["pagos_por_devolver"] == []
    with SessionLocal() as db:
        pago = db.scalars(select(Pago)).one()
        codigo = db.scalar(text("SELECT codigo_carnet FROM inscripciones"))
    assert (pago.registrado_por, pago.monto_centimos) == (admin_id, 21000)
    assert codigo is not None and len(codigo) == 22


@pytest.mark.usefixtures("periodo")
def test_numero_de_operacion_repetido(client: TestClient, admin: tuple[int, Cabecera]) -> None:
    _, cabecera = admin
    primera = _inscribir(client, "71234512")
    segunda = _inscribir(client, "71234513")
    url = f"{ADMIN}/inscripciones/{{}}/pago-manual"
    assert client.post(url.format(primera["id"]), json=_pago(), headers=cabecera).status_code == 200

    respuesta = client.post(url.format(segunda["id"]), json=_pago(), headers=cabecera)
    assert respuesta.status_code == 409
    assert respuesta.json()["codigo"] == "OPERACION_DUPLICADA"

    # El mismo número en otro medio es otro voucher (ux_pagos_operacion es por medio).
    transferencia = _pago(medio="transferencia")
    assert (
        client.post(url.format(segunda["id"]), json=transferencia, headers=cabecera).status_code
        == 200
    )


@pytest.mark.usefixtures("periodo")
def test_monto_incorrecto(client: TestClient, admin: tuple[int, Cabecera]) -> None:
    inscripcion = _inscribir(client)
    respuesta = client.post(
        f"{ADMIN}/inscripciones/{inscripcion['id']}/pago-manual",
        json=_pago(monto_centimos=17000),
        headers=admin[1],
    )
    assert respuesta.status_code == 422
    assert respuesta.json()["codigo"] == "MONTO_NO_COINCIDE"
    assert "S/ 210.00" in respuesta.json()["mensaje"]


@pytest.mark.usefixtures("periodo")
@pytest.mark.parametrize(
    "cambios",
    [
        {"medio": "yape_pasarela"},  # solo medios manuales
        {"numero_operacion": "12AB"},
        {"monto_centimos": 0},
        {"fecha_operacion": (date.today() + timedelta(days=2)).isoformat()},
    ],
)
def test_pago_manual_datos_invalidos(
    client: TestClient, admin: tuple[int, Cabecera], cambios: dict[str, Any]
) -> None:
    inscripcion = _inscribir(client)
    respuesta = client.post(
        f"{ADMIN}/inscripciones/{inscripcion['id']}/pago-manual",
        json=_pago(**cambios),
        headers=admin[1],
    )
    assert respuesta.status_code == 422
    assert respuesta.json()["codigo"] == "DATOS_INVALIDOS"


@pytest.mark.usefixtures("periodo")
def test_no_se_paga_dos_veces(client: TestClient, admin: tuple[int, Cabecera]) -> None:
    url = f"{ADMIN}/inscripciones/{_inscribir(client)['id']}/pago-manual"
    assert client.post(url, json=_pago(), headers=admin[1]).status_code == 200
    respuesta = client.post(url, json=_pago("87654321"), headers=admin[1])
    assert respuesta.status_code == 409
    assert respuesta.json()["codigo"] == "ESTADO_NO_PERMITE"


@pytest.mark.usefixtures("periodo")
def test_pago_tardio_con_cupo(client: TestClient, admin: tuple[int, Cabecera]) -> None:
    inscripcion = _inscribir(client)
    h.vencer(inscripcion["id"])
    respuesta = client.post(
        f"{ADMIN}/inscripciones/{inscripcion['id']}/pago-manual", json=_pago(), headers=admin[1]
    )
    assert respuesta.status_code == 200
    assert respuesta.json()["estado"] == "pendiente_examen"


def test_pago_tardio_sin_cupo_no_se_registra(
    client: TestClient, periodo: int, admin: tuple[int, Cabecera]
) -> None:
    inscripcion = _inscribir(client)
    h.vencer(inscripcion["id"])
    h.llenar(periodo, h.franja_id(), CAPACIDAD, "pendiente_examen")

    respuesta = client.post(
        f"{ADMIN}/inscripciones/{inscripcion['id']}/pago-manual", json=_pago(), headers=admin[1]
    )
    assert respuesta.status_code == 409
    assert respuesta.json()["codigo"] == "CUPO_AGOTADO"
    with SessionLocal() as db:
        assert db.scalar(text("SELECT count(*) FROM pagos")) == 0


# --- Anulación ----------------------------------------------------------------------------


@pytest.mark.usefixtures("periodo")
@pytest.mark.parametrize("cuerpo", [{"motivo": "   "}, {}])
def test_anulacion_sin_motivo(
    client: TestClient, admin: tuple[int, Cabecera], cuerpo: dict[str, Any]
) -> None:
    inscripcion = _inscribir(client)
    respuesta = client.post(
        f"{ADMIN}/inscripciones/{inscripcion['id']}/anulacion", json=cuerpo, headers=admin[1]
    )
    assert respuesta.status_code == 422
    assert respuesta.json()["codigo"] == "DATOS_INVALIDOS"


def test_la_anulacion_libera_el_cupo(
    client: TestClient, periodo: int, admin: tuple[int, Cabecera]
) -> None:
    franja = h.franja_id()
    h.llenar(periodo, franja, CAPACIDAD_DIAS - 1, "pendiente_examen", dias="MJS")
    inscripcion = _inscribir(client)
    assert _cupos(client, franja) == 0

    respuesta = client.post(
        f"{ADMIN}/inscripciones/{inscripcion['id']}/anulacion",
        json={"motivo": "  Se mudó a otra ciudad  "},
        headers=admin[1],
    )

    assert respuesta.status_code == 200
    assert (respuesta.json()["estado"], respuesta.json()["motivo_anulacion"]) == (
        "anulada",
        "Se mudó a otra ciudad",
    )
    assert _cupos(client, franja) == 1
    # Una anulada no se vuelve a anular.
    otra = client.post(
        f"{ADMIN}/inscripciones/{inscripcion['id']}/anulacion",
        json={"motivo": "otra vez"},
        headers=admin[1],
    )
    assert otra.json()["codigo"] == "ESTADO_NO_PERMITE"


# --- Asignar horario ----------------------------------------------------------------------


def _horario(client: TestClient, cabecera: Cabecera, franja_id: int, dias: str) -> int:
    franjas = client.get(f"{ADMIN}/franjas", headers=cabecera).json()
    franja = next(f for f in franjas if f["id"] == franja_id)
    return int(next(x["id"] for x in franja["horarios"] if x["dias"]["codigo"] == dias))


def _nivel(client: TestClient, nombre: str) -> int:
    return int(next(n["id"] for n in client.get(f"{URL}/oferta").json()["niveles"]
                    if n["nombre"] == nombre))  # fmt: skip


@pytest.mark.usefixtures("periodo")
def test_asignar_horario(client: TestClient, admin: tuple[int, Cabecera]) -> None:
    _, cabecera = admin
    inscripcion = _inscribir(client)
    url = f"{ADMIN}/inscripciones/{inscripcion['id']}/horario"
    mjs = _horario(client, cabecera, h.franja_id(), "MJS")
    basico = {"horario_id": mjs, "nivel_id": _nivel(client, "Básico")}

    # Sin pagar, todavía no.
    assert client.post(url, json=basico, headers=cabecera).json()["codigo"] == "ESTADO_NO_PERMITE"
    client.post(f"{ADMIN}/inscripciones/{inscripcion['id']}/pago-manual", json=_pago(),
                headers=cabecera)  # fmt: skip

    # Avanzado entrena LMV: no calza con un horario MJS.
    avanzado = {"horario_id": mjs, "nivel_id": _nivel(client, "Avanzado")}
    respuesta = client.post(url, json=avanzado, headers=cabecera)
    assert (respuesta.status_code, respuesta.json()["codigo"]) == (422, "HORARIO_INVALIDO")

    cayma = h.franja_id(sede="Cayma")
    libres = _cupos(client, cayma, "LMV")
    avanzado["horario_id"] = _horario(client, cabecera, cayma, "LMV")
    traslado = client.post(url, json=avanzado, headers=cabecera)
    assert traslado.status_code == 200
    assert traslado.json()["franja_id"] == cayma
    assert traslado.json()["nivel"] == "Avanzado"
    assert _cupos(client, cayma, "LMV") == libres - 1

    basico["nivel_id"] = _nivel(client, "Intermedio")
    regreso = client.post(url, json=basico, headers=cabecera)
    assert regreso.json()["nivel"] == "Intermedio"
    assert _cupos(client, cayma, "LMV") == libres
    basico["nivel_id"] = _nivel(client, "Básico")

    respuesta = client.post(url, json=basico, headers=cabecera)
    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert (datos["estado"], datos["nivel"], datos["dias"], datos["horario_id"]) == (
        "matriculada",
        "Básico",
        "Martes, jueves y sábado",
        mjs,
    )


# --- Excel y PDF --------------------------------------------------------------------------


@pytest.mark.usefixtures("periodo")
def test_excel_sin_dni_por_defecto(client: TestClient, admin: tuple[int, Cabecera]) -> None:
    _inscribir(client, alumno={"nombres": "=HYPERLINK(1)"})

    respuesta = client.get(f"{ADMIN}/inscripciones.xlsx", headers=admin[1])

    assert respuesta.status_code == 200
    assert (
        respuesta.headers["content-type"]
        == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert respuesta.headers["content-disposition"].endswith('.xlsx"')
    with zipfile.ZipFile(io.BytesIO(respuesta.content)) as libro:
        assert "xl/workbook.xml" in libro.namelist()
        contenido = libro.read("xl/worksheets/sheet1.xml").decode("utf-8")
        resumen = libro.read("xl/worksheets/sheet2.xml").decode("utf-8")
    assert "DNI" not in contenido
    assert "71234512" not in contenido
    assert "INS-0001" in contenido
    assert "=HYPERLINK(1)" in contenido and "<f>" not in contenido
    assert "210" in contenido
    assert "Falta pagar" in contenido and "Pagando" in contenido
    assert "Falta pagar" in resumen

    con_dni = client.get(
        f"{ADMIN}/inscripciones.xlsx", params={"incluir_dni": "true"}, headers=admin[1]
    ).content
    with zipfile.ZipFile(io.BytesIO(con_dni)) as libro:
        contenido_dni = libro.read("xl/worksheets/sheet1.xml").decode("utf-8")
    assert "DNI" in contenido_dni
    assert "71234512" in contenido_dni


@pytest.mark.usefixtures("periodo")
def test_reportes_respetan_si_se_incluyen_inscripciones_anuladas(
    client: TestClient, admin: tuple[int, Cabecera]
) -> None:
    inscripcion = _inscribir(client)
    archivada = client.post(
        f"{ADMIN}/inscripciones/{inscripcion['id']}/archivar",
        json={"motivo": "matricula_duplicada"},
        headers=admin[1],
    )
    assert archivada.status_code == 200

    excel = client.get(f"{ADMIN}/inscripciones.xlsx", headers=admin[1])
    with zipfile.ZipFile(io.BytesIO(excel.content)) as libro:
        hoja_excel = libro.read("xl/worksheets/sheet1.xml").decode("utf-8")
    assert inscripcion["codigo"] not in hoja_excel

    pdf = client.get(
        f"{ADMIN}/inscripciones.pdf",
        params={"incluir_anuladas": "true"},
        headers=admin[1],
    )
    assert inscripcion["codigo"] in PdfReader(io.BytesIO(pdf.content)).pages[0].extract_text()


@pytest.mark.usefixtures("periodo")
def test_excel_indica_el_estado_del_pago(client: TestClient, admin: tuple[int, Cabecera]) -> None:
    pagada = _inscribir(client)
    rechazada = _inscribir(client, dni="71234513")
    sin_pago = _inscribir(client, dni="71234514")
    r = client.post(
        f"{ADMIN}/inscripciones/{pagada['id']}/pago-manual", json=_pago(), headers=admin[1]
    )
    assert r.status_code == 200
    with SessionLocal() as db:
        db.execute(
            text(
                "INSERT INTO pagos (inscripcion_id, medio, monto_centimos, estado, mp_payment_id)"
                " VALUES (:i, 'tarjeta_pasarela', 21000, 'rechazado', '9001')"
            ),
            {"i": rechazada["id"]},
        )
        db.commit()

    contenido = client.get(f"{ADMIN}/inscripciones.xlsx", headers=admin[1]).content
    with zipfile.ZipFile(io.BytesIO(contenido)) as libro:
        xml = libro.read("xl/worksheets/sheet1.xml").decode("utf-8")
    assert "Medio de pago" in xml and "Estado del pago" in xml
    assert pagada["codigo"] in xml and rechazada["codigo"] in xml and sin_pago["codigo"] in xml
    assert "Aprobado" in xml and "Rechazado" in xml


@pytest.mark.usefixtures("periodo")
def test_pdf_reporte_con_formato(client: TestClient, admin: tuple[int, Cabecera]) -> None:
    pagada = _inscribir(client)
    sin_pago = _inscribir(client, dni="71234514")
    r = client.post(
        f"{ADMIN}/inscripciones/{pagada['id']}/pago-manual", json=_pago(), headers=admin[1]
    )
    assert r.status_code == 200

    respuesta = client.get(f"{ADMIN}/inscripciones.pdf", headers=admin[1])

    assert respuesta.status_code == 200
    assert respuesta.headers["content-type"] == "application/pdf"
    assert respuesta.headers["content-disposition"].startswith("attachment;")
    texto = PdfReader(io.BytesIO(respuesta.content)).pages[0].extract_text()
    assert "Talentos AQP" in texto and "Reporte de inscripciones" in texto
    assert pagada["codigo"] in texto and sin_pago["codigo"] in texto
    assert "S/ 210.00" in texto
    assert "Pagado, falta examen" in texto
    assert "Pensión mensual" in texto
    assert "71234514" not in texto
    con_dni = client.get(
        f"{ADMIN}/inscripciones.pdf", params={"incluir_dni": "true"}, headers=admin[1]
    )
    assert "71234514" in PdfReader(io.BytesIO(con_dni.content)).pages[0].extract_text()


def test_columnas_pdf_caben_en_el_ancho_util() -> None:
    fila = FilaReporte(
        codigo="INS-0001",
        alumno="Daniela Coila",
        apoderado="Andre Huaroc",
        telefono="944899860",
        correo=None,
        sede="Don Bosco",
        categoria="Niños",
        horario="08:00–09:30",
        nivel=None,
        dias=None,
        estado="Reserva vencida",
        conceptos="Matrícula + Pensión mensual",
        plan="Mensual",
        uniforme=None,
        talla=None,
        total="S/ 200.00",
        total_centimos=20000,
        medio_pago=None,
        estado_pago=None,
        numero_operacion=None,
        fecha_operacion=None,
    )
    datos = DatosReporte(
        filas=[fila],
        incluir_dni=True,
        periodo="2027",
        fecha_emision=datetime.now(UTC),
    )

    tabla = _tabla(datos, _estilos())
    ancho_util = landscape(A4)[0] - 30 * mm
    assert sum(tabla._argW) <= ancho_util


# --- Uniforme ----------------------------------------------------------------------------


@pytest.mark.usefixtures("periodo")
def test_con_uniforme_se_cobra_y_se_detalla(
    client: TestClient, admin: tuple[int, Cabecera]
) -> None:
    _, familia = h.usuario()
    inscripcion = client.post(URL, json=h.cuerpo(talla_uniforme="14"), headers=familia).json()
    assert inscripcion["monto_uniforme_centimos"] == 9000
    assert inscripcion["talla_uniforme"] == "14"
    assert inscripcion["monto_total_centimos"] == 30000

    # La academia registra los S/ 300; con S/ 210 no se aprueba.
    url = f"{ADMIN}/inscripciones/{inscripcion['id']}/pago-manual"
    incompleto = client.post(url, json=_pago(), headers=admin[1])
    assert incompleto.json()["codigo"] == "MONTO_NO_COINCIDE"
    pagado = client.post(url, json=_pago(monto_centimos=30000), headers=admin[1])
    assert pagado.status_code == 200, pagado.json()
    assert pagado.json()["monto_uniforme_centimos"] == 9000

    pdf = client.get(f"{URL}/{inscripcion['id']}/comprobante", headers=familia).content
    texto = PdfReader(io.BytesIO(pdf)).pages[0].extract_text()
    assert "S/ 90.00 (talla 14)" in texto and "S/ 300.00" in texto

    contenido = client.get(f"{ADMIN}/inscripciones.xlsx", headers=admin[1]).content
    with zipfile.ZipFile(io.BytesIO(contenido)) as libro:
        xml = libro.read("xl/worksheets/sheet1.xml").decode("utf-8")
    assert "S/ 90.00" in xml and "14" in xml and "300.0" in xml


@pytest.mark.usefixtures("periodo")
@pytest.mark.parametrize("talla", ["10", "XXL", "m", ""])
def test_una_talla_que_no_existe_no_se_acepta(client: TestClient, talla: str) -> None:
    _, familia = h.usuario()
    respuesta = client.post(URL, json=h.cuerpo(talla_uniforme=talla), headers=familia)
    assert respuesta.status_code == 422


@pytest.mark.usefixtures("periodo", "restaurar_tarifas")
def test_cambiar_el_precio_del_uniforme_no_toca_lo_ya_reservado(
    client: TestClient, admin: tuple[int, Cabecera]
) -> None:
    _, familia = h.usuario()
    client.post(URL, json=h.cuerpo(talla_uniforme="14"), headers=familia)
    nueva = {
        "concepto": "uniforme",
        "monto_centimos": 9500,
        "vigente_desde": hoy_en_lima().isoformat(),
    }
    assert client.patch(f"{ADMIN}/tarifas", json=nueva, headers=admin[1]).status_code == 200
    assert client.get(f"{URL}/oferta").json()["tarifas"]["uniforme"] == 9500
    assert client.get(URL, headers=familia).json()[0]["monto_total_centimos"] == 30000


# --- Tarifas y franjas (el catálogo no se borra entre tests: se restaura) ----------------


@pytest.fixture
def restaurar_tarifas() -> Iterator[None]:
    with SessionLocal() as db:
        originales = db.execute(text("SELECT id, monto_centimos, vigente_hasta FROM tarifas")).all()
    yield
    with SessionLocal() as db:
        ids = [fila.id for fila in originales]
        db.execute(text("DELETE FROM tarifas WHERE NOT (id = ANY(:ids))"), {"ids": ids})
        for fila in originales:
            db.execute(
                text("UPDATE tarifas SET monto_centimos = :m, vigente_hasta = :h WHERE id = :id"),
                {"m": fila.monto_centimos, "h": fila.vigente_hasta, "id": fila.id},
            )
        db.commit()


@pytest.mark.usefixtures("periodo", "restaurar_tarifas")
def test_editar_tarifas(client: TestClient, admin: tuple[int, Cabecera]) -> None:
    _, cabecera = admin
    url = f"{ADMIN}/tarifas"
    manana = (hoy_en_lima() + timedelta(days=1)).isoformat()
    assert {
        t["concepto"]: t["monto_centimos"]
        for t in client.get(url, headers=cabecera).json()
        if t["vigente_hasta"] is None
    } == {
        "matricula": 3500,
        "mensual": 17500,
        "uniforme": 9000,
    }

    nueva = {"concepto": "mensual", "monto_centimos": 18000, "vigente_desde": manana}
    tarifas = client.patch(url, json=nueva, headers=cabecera).json()
    mensual = [t for t in tarifas if t["concepto"] == "mensual"]
    assert [(t["monto_centimos"], t["vigente_desde"], t["vigente_hasta"]) for t in mensual] == [
        (18000, manana, None),
        (17500, "2026-12-15", hoy_en_lima().isoformat()),
        (17000, "2026-12-14", "2026-12-14"),
    ]
    # Hoy sigue el precio anterior.
    assert client.get(f"{URL}/oferta").json()["tarifas"]["mensual"] == 17500

    # El mismo día se corrige el monto; antes de lo programado, no.
    corregida = client.patch(url, json={**nueva, "monto_centimos": 18500}, headers=cabecera)
    assert [t["monto_centimos"] for t in corregida.json() if t["concepto"] == "mensual"][0] == 18500
    hoy = {**nueva, "vigente_desde": hoy_en_lima().isoformat()}
    respuesta = client.patch(url, json=hoy, headers=cabecera)
    assert (respuesta.status_code, respuesta.json()["codigo"]) == (422, "TARIFA_INVALIDA")

    # Un precio nuevo de un plan sin precio (semestral) aparece en la oferta.
    semestral = {"concepto": "semestral", "monto_centimos": 90000,
                 "vigente_desde": hoy_en_lima().isoformat()}  # fmt: skip
    assert client.patch(url, json=semestral, headers=cabecera).status_code == 200
    assert client.get(f"{URL}/oferta").json()["tarifas"]["semestral"] == 90000


@pytest.mark.usefixtures("restaurar_tarifas")
def test_tarifa_con_fecha_pasada(client: TestClient, admin: tuple[int, Cabecera]) -> None:
    ayer = (hoy_en_lima() - timedelta(days=1)).isoformat()
    respuesta = client.patch(
        f"{ADMIN}/tarifas",
        json={"concepto": "mensual", "monto_centimos": 18000, "vigente_desde": ayer},
        headers=admin[1],
    )
    assert respuesta.status_code == 422
    assert respuesta.json()["codigo"] == "TARIFA_INVALIDA"


@pytest.mark.usefixtures("periodo")
def test_activar_y_desactivar_franja(client: TestClient, admin: tuple[int, Cabecera]) -> None:
    _, cabecera = admin
    franja = h.franja_id()
    url = f"{ADMIN}/franjas/{franja}"
    try:
        respuesta = client.patch(url, json={"activa": False}, headers=cabecera)
        assert respuesta.status_code == 200
        assert respuesta.json()["activa"] is False
        assert franja not in [f["id"] for f in client.get(f"{URL}/oferta").json()["franjas"]]
        todas = client.get(f"{ADMIN}/franjas", headers=cabecera).json()
        assert next(f for f in todas if f["id"] == franja)["activa"] is False
        # Inactiva, ya no se puede reservar en ella.
        _, apoderado = h.usuario()
        assert client.post(URL, json=h.cuerpo(), headers=apoderado).status_code == 404
    finally:
        client.patch(url, json={"activa": True}, headers=cabecera)
    assert franja in [f["id"] for f in client.get(f"{URL}/oferta").json()["franjas"]]
