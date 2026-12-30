"""Reportes Excel y PDF de inscripciones para el panel admin (RF-16).

El PDF lleva encabezado de la academia, tabla estilizada, resumen por estado y
paginación. Usa ReportLab, que ya está entre las dependencias.

La generación no depende de la base de datos: recibe los datos ya armados.
"""

from dataclasses import dataclass
from datetime import datetime
from io import BytesIO
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile
from zoneinfo import ZoneInfo

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import (
    BaseDocTemplate,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ZONA_LIMA = ZoneInfo("America/Lima")

_GRIS = colors.HexColor("#5b6470")
_LINEA = colors.HexColor("#d5dae0")
_FONDO_CABECERA = colors.HexColor("#1b3a5c")
_FONDO_ZEBRA = colors.HexColor("#f4f6f8")
_FONDO_RESUMEN = colors.HexColor("#eef2f6")


@dataclass(frozen=True, slots=True)
class FilaReporte:
    """Una inscripción ya formateada que comparten ambos reportes."""

    codigo: str
    alumno: str
    apoderado: str
    telefono: str | None
    correo: str | None
    sede: str
    categoria: str
    horario: str
    nivel: str | None
    dias: str | None
    estado: str
    conceptos: str
    plan: str
    uniforme: str | None
    talla: str | None
    total: str
    total_centimos: int
    medio_pago: str | None
    estado_pago: str | None
    numero_operacion: str | None
    fecha_operacion: str | None
    dni: str | None = None


@dataclass(frozen=True, slots=True)
class DatosReporte:
    filas: list[FilaReporte]
    incluir_dni: bool
    periodo: str  # "2027"
    fecha_emision: datetime  # con zona horaria; se muestra en hora de Lima

    def __post_init__(self) -> None:
        if self.fecha_emision.tzinfo is None:
            raise ValueError("fecha_emision debe tener zona horaria.")


# (título, campo, ancho relativo, alineación). El DNI es opcional: si no se pide,
# se saca de la tabla (RF-16).
_COLUMNAS: list[tuple[str, str, float, str]] = [
    ("Código", "codigo", 0.08, "LEFT"),
    ("Alumno", "alumno", 0.15, "LEFT"),
    ("DNI", "dni", 0.08, "LEFT"),
    ("Apoderado", "apoderado", 0.12, "LEFT"),
    ("Teléfono", "telefono", 0.07, "LEFT"),
    ("Sede · Horario", "_sede_horario", 0.105, "LEFT"),
    ("Nivel", "nivel", 0.065, "LEFT"),
    ("Estado", "estado", 0.09, "LEFT"),
    ("Pagando", "conceptos", 0.13, "LEFT"),
    ("Plan", "plan", 0.055, "LEFT"),
    ("Uniforme", "uniforme_compacto", 0.075, "LEFT"),
    ("Total", "total", 0.06, "RIGHT"),
    ("Pago", "pago_compacto", 0.08, "LEFT"),
    ("N.º operación", "numero_operacion", 0.085, "LEFT"),
]


def _columnas(incluir_dni: bool) -> list[tuple[str, str, float, str]]:
    return [c for c in _COLUMNAS if incluir_dni or c[0] != "DNI"]


def _celda(valor: str | None) -> str:
    """Escapa el texto para los párrafos de ReportLab y muestra — en vacío."""
    texto = (valor or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return texto if texto else "—"


def _estilos() -> dict[str, ParagraphStyle]:
    base = ParagraphStyle("base", fontName="Helvetica", fontSize=7.5, leading=9.5)
    return {
        "marca": ParagraphStyle(
            "marca", parent=base, fontName="Helvetica-Bold", fontSize=15, leading=18
        ),
        "subtitulo": ParagraphStyle("subtitulo", parent=base, textColor=_GRIS, fontSize=9),
        "meta": ParagraphStyle("meta", parent=base, textColor=_GRIS, fontSize=8),
        "cabecera": ParagraphStyle(
            "cabecera",
            parent=base,
            fontName="Helvetica-Bold",
            textColor=colors.white,
            fontSize=7.5,
        ),
        "cuerpo": ParagraphStyle("cuerpo", parent=base),
        "total": ParagraphStyle("total", parent=base, alignment=TA_RIGHT),
        "resumen": ParagraphStyle(
            "resumen", parent=base, fontName="Helvetica-Bold", fontSize=8.5, leading=12
        ),
        "pie": ParagraphStyle("pie", parent=base, fontSize=7, textColor=_GRIS, alignment=TA_CENTER),
    }


def _texto_celda(fila: FilaReporte, campo: str) -> str:
    if campo == "_sede_horario":
        return f"{fila.sede} {fila.horario}"
    if campo == "uniforme_compacto":
        if not fila.uniforme:
            return ""
        return f"{fila.uniforme} (talla {fila.talla})" if fila.talla else fila.uniforme
    if campo == "pago_compacto":
        partes = [fila.medio_pago or "—"]
        if fila.estado_pago and fila.estado_pago != "Aprobado":
            partes.append(fila.estado_pago)
        return " · ".join(partes)
    valor = getattr(fila, campo)
    return valor if valor is not None else ""


def _encabezado(datos: DatosReporte, estilos: dict[str, ParagraphStyle]) -> list[object]:
    emision = datos.fecha_emision.astimezone(ZONA_LIMA)
    return [
        Paragraph("Talentos AQP", estilos["marca"]),
        Paragraph("Academia de vóley · Reporte de inscripciones", estilos["subtitulo"]),
        Paragraph(
            f"Periodo {datos.periodo} · {len(datos.filas)} inscripciones · "
            f"emitido el {emision:%d/%m/%Y %H:%M} (hora de Lima)",
            estilos["meta"],
        ),
        Spacer(1, 4 * mm),
    ]


def _tabla(datos: DatosReporte, estilos: dict[str, ParagraphStyle]) -> Table:
    columnas = _columnas(datos.incluir_dni)
    ancho_util = landscape(A4)[0] - 30 * mm
    peso_total = sum(peso for _, _, peso, _ in columnas)
    anchos = [ancho_util * peso / peso_total for _, _, peso, _ in columnas]

    filas_tabla = [
        [Paragraph(titulo, estilos["cabecera"]) for titulo, _, _, _ in columnas],
        *[
            [
                Paragraph(
                    _celda(_texto_celda(fila, campo)),
                    estilos["total"] if alinear == "RIGHT" else estilos["cuerpo"],
                )
                for _, campo, _, alinear in columnas
            ]
            for fila in datos.filas
        ],
    ]
    tabla = Table(filas_tabla, colWidths=anchos, repeatRows=1)
    tabla.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), _FONDO_CABECERA),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LINEBELOW", (0, 1), (-1, -1), 0.4, _LINEA),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, _FONDO_ZEBRA]),
                ("TOPPADDING", (0, 0), (-1, -1), 3.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return tabla


def _resumen(datos: DatosReporte, estilos: dict[str, ParagraphStyle]) -> Table:
    """Totales por estado y monto de pagos aprobados."""
    por_estado: dict[str, int] = {}
    aprobados_centimos = 0
    for fila in datos.filas:
        por_estado[fila.estado] = por_estado.get(fila.estado, 0) + 1
        if fila.estado_pago == "Aprobado":
            aprobados_centimos += fila.total_centimos

    celdas = [f"{estado}: {n}" for estado, n in sorted(por_estado.items())]
    if aprobados_centimos:
        celdas.append(f"Pagos aprobados: S/ {aprobados_centimos / 100:,.2f}")
    return Table(
        [[Paragraph("  ·  ".join(celdas), estilos["resumen"])]],
        colWidths=[landscape(A4)[0] - 30 * mm],
        style=TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), _FONDO_RESUMEN),
                ("BOX", (0, 0), (-1, -1), 0.5, _LINEA),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        ),
    )


def generar_reporte_pdf(datos: DatosReporte) -> bytes:
    """PDF A4 horizontal con la tabla de inscripciones y un resumen al final."""
    estilos = _estilos()
    ancho = landscape(A4)[0]

    def pie(canvas: Canvas, documento: BaseDocTemplate) -> None:
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(_GRIS)
        canvas.drawCentredString(ancho / 2, 8 * mm, f"Página {documento.page}")
        canvas.restoreState()

    contenido = _encabezado(datos, estilos)
    if datos.filas:
        contenido += [_tabla(datos, estilos), Spacer(1, 4 * mm), _resumen(datos, estilos)]
    else:
        contenido += [Paragraph("No hay inscripciones con esos filtros.", estilos["meta"])]

    salida = BytesIO()
    documento = SimpleDocTemplate(
        salida,
        pagesize=landscape(A4),
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=12 * mm,
        bottomMargin=14 * mm,
        title=f"Reporte de inscripciones {datos.periodo}",
        author="Talentos AQP",
        subject="Reporte de inscripciones",
    )
    documento.build(contenido, onFirstPage=pie, onLaterPages=pie)
    return salida.getvalue()


def _columna_excel(indice: int) -> str:
    resultado = ""
    while indice:
        indice, resto = divmod(indice - 1, 26)
        resultado = chr(65 + resto) + resultado
    return resultado


def _celda_excel(columna: int, fila: int, valor: object, estilo: int = 0) -> str:
    referencia = f"{_columna_excel(columna)}{fila}"
    estilo_xml = f' s="{estilo}"' if estilo else ""
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        return f'<c r="{referencia}"{estilo_xml}><v>{valor}</v></c>'
    texto = escape("" if valor is None else str(valor))
    return (
        f'<c r="{referencia}" t="inlineStr"{estilo_xml}>'
        f'<is><t xml:space="preserve">{texto}</t></is></c>'
    )


def _hoja_excel(filas: list[list[object]], anchos: list[int], *, filtro: bool = False) -> str:
    filas_xml = []
    for numero, valores in enumerate(filas, start=1):
        celdas = "".join(
            _celda_excel(
                indice,
                numero,
                valor,
                1 if numero == 1 else 2 if isinstance(valor, float) else 0,
            )
            for indice, valor in enumerate(valores, start=1)
        )
        filas_xml.append(f'<row r="{numero}">{celdas}</row>')
    columnas = "".join(
        f'<col min="{indice}" max="{indice}" width="{ancho}" customWidth="1"/>'
        for indice, ancho in enumerate(anchos, start=1)
    )
    rango = f"A1:{_columna_excel(len(anchos))}{max(1, len(filas))}"
    auto_filtro = f'<autoFilter ref="{rango}"/>' if filtro and len(filas) > 1 else ""
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<sheetViews><sheetView workbookViewId="0">'
        '<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>'
        "</sheetView></sheetViews>"
        f"<cols>{columnas}</cols><sheetData>{''.join(filas_xml)}</sheetData>{auto_filtro}"
        "</worksheet>"
    )


def generar_reporte_excel(datos: DatosReporte) -> bytes:
    """Libro XLSX con el listado filtrado y un resumen de inscripciones por estado."""
    encabezado: list[object] = [
        "Código",
        "Alumno",
        *(["DNI"] if datos.incluir_dni else []),
        "Apoderado",
        "Teléfono",
        "Correo",
        "Sede",
        "Categoría",
        "Horario",
        "Nivel",
        "Días",
        "Estado",
        "Pagando",
        "Plan",
        "Uniforme",
        "Talla",
        "Total (S/)",
        "Medio de pago",
        "Estado del pago",
        "N.º de operación",
        "Fecha de operación",
    ]
    filas: list[list[object]] = [encabezado]
    for item in datos.filas:
        fila: list[object] = [item.codigo, item.alumno]
        if datos.incluir_dni:
            fila.append(item.dni)
        fila.extend(
            [
                item.apoderado,
                item.telefono,
                item.correo,
                item.sede,
                item.categoria,
                item.horario,
                item.nivel,
                item.dias,
                item.estado,
                item.conceptos,
                item.plan,
                item.uniforme,
                item.talla,
                item.total_centimos / 100,
                item.medio_pago,
                item.estado_pago,
                item.numero_operacion,
                item.fecha_operacion,
            ]
        )
        filas.append(fila)

    resumen_estado: dict[str, int] = {}
    aprobados = 0
    for item in datos.filas:
        resumen_estado[item.estado] = resumen_estado.get(item.estado, 0) + 1
        if item.estado_pago == "Aprobado":
            aprobados += item.total_centimos
    resumen: list[list[object]] = [
        ["Reporte de inscripciones", f"Periodo {datos.periodo}"],
        ["Inscripciones", len(datos.filas)],
        ["Estado", "Cantidad"],
        *[[estado, total] for estado, total in sorted(resumen_estado.items())],
        ["Pagos aprobados (S/)", aprobados / 100],
    ]

    salida = BytesIO()
    contenido_tipos = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="'
        'application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="'
        'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="'
        'application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '<Override PartName="/xl/worksheets/sheet2.xml" ContentType="'
        'application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="'
        'application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        "</Types>"
    )
    raiz_relaciones = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="xl/workbook.xml"/>'
        "</Relationships>"
    )
    libro = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheets><sheet name="Inscripciones" sheetId="1" r:id="rId1"/>'
        '<sheet name="Resumen" sheetId="2" r:id="rId2"/></sheets></workbook>'
    )
    relaciones_libro = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
        'Target="worksheets/sheet1.xml"/>'
        '<Relationship Id="rId2" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
        'Target="worksheets/sheet2.xml"/>'
        '<Relationship Id="rId3" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
        'Target="styles.xml"/>'
        "</Relationships>"
    )
    estilos = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<numFmts count="1"><numFmt numFmtId="164" formatCode="#,##0.00"/></numFmts>'
        '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font>'
        '<font><b/><color rgb="FFFFFFFF"/><sz val="11"/><name val="Calibri"/></font></fonts>'
        '<fills count="3"><fill><patternFill patternType="none"/></fill>'
        '<fill><patternFill patternType="gray125"/></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FF38378C"/>'
        '<bgColor indexed="64"/></patternFill></fill></fills>'
        '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" '
        'borderId="0"/></cellStyleXfs>'
        '<cellXfs count="3"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/>'
        '<xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" '
        'applyNumberFormat="1"/></cellXfs>'
        '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
        "</styleSheet>"
    )
    with ZipFile(salida, "w", ZIP_DEFLATED) as libro_xlsx:
        libro_xlsx.writestr("[Content_Types].xml", contenido_tipos)
        libro_xlsx.writestr("_rels/.rels", raiz_relaciones)
        libro_xlsx.writestr("xl/workbook.xml", libro)
        libro_xlsx.writestr("xl/_rels/workbook.xml.rels", relaciones_libro)
        libro_xlsx.writestr("xl/styles.xml", estilos)
        libro_xlsx.writestr(
            "xl/worksheets/sheet1.xml",
            _hoja_excel(
                filas,
                [
                    16,
                    28,
                    *([14] if datos.incluir_dni else []),
                    26,
                    15,
                    32,
                    18,
                    24,
                    16,
                    18,
                    24,
                    18,
                    30,
                    18,
                    18,
                    16,
                    14,
                    20,
                    20,
                    20,
                    20,
                ],
                filtro=True,
            ),
        )
        libro_xlsx.writestr("xl/worksheets/sheet2.xml", _hoja_excel(resumen, [30, 18]))
    return salida.getvalue()
