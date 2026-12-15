"""Comprobante de matrícula en PDF (VG-10)."""

import dataclasses
from collections.abc import Iterator
from datetime import UTC, datetime
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader

from app.core.config import get_settings
from app.main import create_app
from app.modules.inscripciones.comprobante import (
    NOTA_DIAS,
    DatosComprobante,
    datos_de_ejemplo,
    formato_soles,
    generar_comprobante_pdf,
)
from app.modules.inscripciones.models.enums import MedioPago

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
        "Mensual",
        "S/ 200.00",
        "Yape (Mercado Pago)",
        "PAGADO",
        "recoger el carné",
    ):
        assert esperado in texto, esperado
    # La nota puede partirse en varias líneas.
    assert " ".join(NOTA_DIAS.split()) in " ".join(texto.split())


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
