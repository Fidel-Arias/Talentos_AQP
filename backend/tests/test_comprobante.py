"""Comprobante de matrícula en PDF (VG-10)."""

import dataclasses
from collections.abc import Iterator
from datetime import UTC, datetime
from io import BytesIO

import ayudas as h
import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader

from app.core.config import get_settings
from app.main import create_app
from app.modules.auth.models import Rol
from app.modules.inscripciones.comprobante import (
    NOTA_DIAS,
    DatosComprobante,
    datos_de_ejemplo,
    formato_soles,
    generar_comprobante_pdf,
)
from app.modules.inscripciones.models.enums import MedioPago
from app.modules.inscripciones.service import hoy_en_lima

# 02:30 UTC del 15-dic = 21:30 del 14-dic en Lima (UTC-5).
EMISION = datetime(2026, 12, 15, 2, 30, tzinfo=UTC)


def _texto(pdf: bytes) -> str:
    lector = PdfReader(BytesIO(pdf))
    return "\n".join(pagina.extract_text() for pagina in lector.pages)


@pytest.fixture
def datos() -> DatosComprobante:
    return datos_de_ejemplo(EMISION)


def test_es_un_pdf_de_una_pagina(datos: DatosComprobante) -> None:
    pdf = generar_comprobante_pdf(datos)
    assert pdf.startswith(b"%PDF")
    assert len(PdfReader(BytesIO(pdf)).pages) == 1


def test_el_caso_mas_largo_entra_en_una_pagina(datos: DatosComprobante) -> None:
    """Pendiente (texto más largo) y un nombre que ocupa dos líneas."""
    largo = dataclasses.replace(
        datos,
        alumno="María de los Ángeles Fernández Villanueva de la Cruz",
        pagado=False,
        medio_pago=None,
        uniforme_centimos=9000,
        talla_uniforme="XL",
    )
    pdf = generar_comprobante_pdf(largo)
    assert len(PdfReader(BytesIO(pdf)).pages) == 1
    assert "Emitido el" in _texto(pdf)


def test_contiene_los_datos_de_la_inscripcion(datos: DatosComprobante) -> None:
    texto = _texto(generar_comprobante_pdf(datos))
    for esperado in (
        "Talentos AQP",
        "INS-0123",
        "Ana Lucía Pérez Quispe",
        "71234512",
        "Don Bosco",
        "Señoritas 13–17",
        "08:00 a 09:30",
        "01/03/2027",
        "Matrícula anual",
        "S/ 35.00",
        "Plan mensual",
        "S/ 175.00",
        "Total",
        "S/ 210.00",
        "Yape (Mercado Pago)",
        "PAGADO",
        "recoger el carné",
    ):
        assert esperado in texto, esperado
    # La nota puede partirse en varias líneas.
    assert " ".join(NOTA_DIAS.split()) in " ".join(texto.split())


def test_detalla_la_compra_del_uniforme(datos: DatosComprobante) -> None:
    assert "uniforme" not in _texto(generar_comprobante_pdf(datos))
    texto = _texto(
        generar_comprobante_pdf(
            dataclasses.replace(datos, uniforme_centimos=9000, talla_uniforme="XL")
        )
    )
    for esperado in ("Compra de uniforme", "S/ 90.00 (talla XL)", "S/ 300.00"):
        assert esperado in texto, esperado


def test_la_fecha_de_emision_va_en_hora_de_lima(datos: DatosComprobante) -> None:
    assert "14/12/2026 21:30" in _texto(generar_comprobante_pdf(datos))


def test_pendiente_de_pago(datos: DatosComprobante) -> None:
    pendiente = dataclasses.replace(datos, pagado=False, medio_pago=None)
    texto = _texto(generar_comprobante_pdf(pendiente))
    assert "PENDIENTE DE PAGO" in texto
    assert "no acredita el pago" in texto
    assert "PAGADO\n" not in texto


def test_medio_manual(datos: DatosComprobante) -> None:
    transferencia = dataclasses.replace(datos, medio_pago=MedioPago.TRANSFERENCIA)
    assert "Transferencia bancaria" in _texto(generar_comprobante_pdf(transferencia))


def test_escapa_el_texto(datos: DatosComprobante) -> None:
    raro = dataclasses.replace(datos, alumno="Ana <b> & Co")
    assert "Ana <b> & Co" in _texto(generar_comprobante_pdf(raro))


def test_exige_fecha_con_zona_horaria(datos: DatosComprobante) -> None:
    with pytest.raises(ValueError, match="zona horaria"):
        dataclasses.replace(datos, fecha_emision=datetime(2026, 12, 14, 9, 0))


@pytest.mark.parametrize(
    ("centimos", "texto"),
    [(0, "S/ 0.00"), (3000, "S/ 30.00"), (20005, "S/ 200.05"), (170000, "S/ 1,700.00")],
)
def test_formato_soles(centimos: int, texto: str) -> None:
    assert formato_soles(centimos) == texto


# --- Endpoint de ejemplo -------------------------------------------------------------


def test_ejemplo_en_desarrollo(client: TestClient) -> None:
    respuesta = client.get("/api/v1/inscripciones/comprobante/ejemplo")
    assert respuesta.status_code == 200
    assert respuesta.headers["content-type"] == "application/pdf"
    assert respuesta.headers["content-disposition"] == (
        'attachment; filename="comprobante-INS-0123.pdf"'
    )
    assert respuesta.headers["cache-control"] == "no-store"
    assert respuesta.content.startswith(b"%PDF")


@pytest.fixture
def cliente_produccion(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("ENTORNO", "produccion")
    monkeypatch.setenv("JWT_SECRET", "x" * 40)
    get_settings.cache_clear()
    try:
        yield TestClient(create_app(), base_url="https://testserver")
    finally:
        get_settings.cache_clear()


def test_ejemplo_no_existe_en_produccion(cliente_produccion: TestClient) -> None:
    respuesta = cliente_produccion.get("/api/v1/inscripciones/comprobante/ejemplo")
    assert respuesta.status_code == 404


# --- Endpoint del apoderado (VG-10) --------------------------------------------------


def _inscribir_y_pagar(client: TestClient, pagar: bool) -> tuple[dict[str, object], dict[str, str]]:
    """Una inscripción de un apoderado nuevo; si ``pagar``, el admin registra el Yape."""
    _, cabecera = h.usuario()
    inscripcion = client.post(h.URL, json=h.cuerpo(), headers=cabecera).json()
    if pagar:
        _, admin = h.usuario(Rol.ADMIN)
        pago = {
            "medio": "yape_directo",
            "numero_operacion": "12345678",
            "fecha_operacion": hoy_en_lima().isoformat(),
            "monto_centimos": 21000,
        }
        respuesta = client.post(
            f"{h.URL}/admin/inscripciones/{inscripcion['id']}/pago-manual",
            json=pago,
            headers=admin,
        )
        assert respuesta.status_code == 200, respuesta.json()
    return inscripcion, cabecera


@pytest.mark.usefixtures("periodo")
def test_comprobante_de_una_inscripcion_pagada(client: TestClient) -> None:
    inscripcion, cabecera = _inscribir_y_pagar(client, pagar=True)

    respuesta = client.get(f"{h.URL}/{inscripcion['id']}/comprobante", headers=cabecera)

    assert respuesta.status_code == 200
    assert respuesta.headers["content-type"] == "application/pdf"
    assert respuesta.headers["cache-control"] == "no-store"
    codigo = inscripcion["codigo"]
    assert respuesta.headers["content-disposition"] == (
        f'attachment; filename="comprobante-{codigo}.pdf"'
    )
    texto = _texto(respuesta.content)
    for esperado in (
        str(codigo),
        "Ana Lucía Pérez Quispe",
        "71234512",
        "Don Bosco",
        "Señoritas 13–17",
        "Matrícula anual",
        "S/ 35.00",
        "Plan mensual",
        "S/ 175.00",
        "S/ 210.00",
        "01/03/2027",
        "Yape directo",
        "PAGADO",
    ):
        assert esperado in texto, esperado
    assert "PENDIENTE DE PAGO" not in texto


@pytest.mark.usefixtures("periodo")
def test_comprobante_pendiente_de_pago(client: TestClient) -> None:
    inscripcion, cabecera = _inscribir_y_pagar(client, pagar=False)

    respuesta = client.get(f"{h.URL}/{inscripcion['id']}/comprobante", headers=cabecera)

    assert respuesta.status_code == 200
    assert "PENDIENTE DE PAGO" in _texto(respuesta.content)


@pytest.mark.usefixtures("periodo")
def test_comprobante_de_otro_apoderado_es_404(client: TestClient) -> None:
    inscripcion, _ = _inscribir_y_pagar(client, pagar=True)
    _, ajeno = h.usuario()

    respuesta = client.get(f"{h.URL}/{inscripcion['id']}/comprobante", headers=ajeno)

    assert respuesta.status_code == 404
    assert respuesta.json()["codigo"] == "NO_ENCONTRADO"


@pytest.mark.usefixtures("periodo")
def test_comprobante_de_una_reserva_vencida_es_409(client: TestClient) -> None:
    inscripcion, cabecera = _inscribir_y_pagar(client, pagar=False)
    h.vencer(int(str(inscripcion["id"])))

    respuesta = client.get(f"{h.URL}/{inscripcion['id']}/comprobante", headers=cabecera)

    assert respuesta.status_code == 409
    assert respuesta.json()["codigo"] == "ESTADO_NO_PERMITE"


def test_comprobante_exige_sesion_de_apoderado(client: TestClient) -> None:
    assert client.get(f"{h.URL}/1/comprobante").status_code == 401
    _, admin = h.usuario(Rol.ADMIN)
    assert client.get(f"{h.URL}/1/comprobante", headers=admin).status_code == 403


def test_con_horario_asignado_muestra_dias_y_nivel(datos: DatosComprobante) -> None:
    matriculado = dataclasses.replace(datos, nivel="Básico", dias="Martes, jueves y sábado")
    texto = " ".join(_texto(generar_comprobante_pdf(matriculado)).split())
    assert "Días de entrenamiento: martes, jueves y sábado (nivel Básico)." in texto
    assert "se asignan en la primera clase" not in texto
