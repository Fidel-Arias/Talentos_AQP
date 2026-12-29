"""Comprobante de matrícula en PDF (VG-10).

Reemplaza al carnet digital en la Entrega 1 (diseño de interfaces, tabla 4-2, P-08): el
apoderado lo descarga en el celular y lo presenta en la academia para recoger el carné.

La generación no depende de la base de datos: recibe un ``DatosComprobante`` ya armado.
El endpoint real (``GET /inscripciones/{id}/comprobante``, en ``comprobante_service.py``)
arma los datos desde la inscripción y verifica que sea del apoderado.

Se usa ReportLab porque es Python puro (WeasyPrint necesita librerías del sistema en
Docker). Con las fuentes estándar del PDF (Helvetica) se cubren tildes y la ñ.
"""

from dataclasses import dataclass
from datetime import date, datetime, time
from io import BytesIO
from zoneinfo import ZoneInfo

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.modules.inscripciones.models.enums import MedioPago, Plan

ZONA_LIMA = ZoneInfo("America/Lima")

# Página angosta (ancho de A6, 105 mm): en el celular se ve a lo ancho de la pantalla
# con letra legible, sin hacer zoom. El contenido entra en una sola página.
ANCHO_PAGINA = 105 * mm
ALTO_PAGINA = 175 * mm
MARGEN = 7 * mm

NOTA_DIAS = "Días de entrenamiento: según nivel, se asignan en la primera clase."

TEXTO_PLAN = {Plan.MENSUAL: "Mensual", Plan.SEMESTRAL: "Semestral", Plan.ANUAL: "Anual"}
TEXTO_MEDIO = {
    MedioPago.YAPE_PASARELA: "Yape (Mercado Pago)",
    MedioPago.TARJETA_PASARELA: "Tarjeta (Mercado Pago)",
    MedioPago.YAPE_DIRECTO: "Yape directo",
    MedioPago.PLIN: "Plin",
    MedioPago.EFECTIVO: "Efectivo",
    MedioPago.TRANSFERENCIA: "Transferencia bancaria",
}

_VERDE = colors.HexColor("#1b7a3a")
_AMBAR = colors.HexColor("#9a5b00")
_GRIS = colors.HexColor("#5b6470")
_LINEA = colors.HexColor("#d5dae0")


@dataclass(frozen=True, slots=True)
class DatosComprobante:
    codigo: str
    alumno: str  # nombres y apellidos
    dni: str
    sede: str
    categoria: str
    hora_inicio: time  # hora de Lima
    hora_fin: time
    fecha_inicio: date
    plan: Plan
    matricula_centimos: int  # matrícula anual (0 si no se cobra)
    plan_centimos: int  # primera cuota del plan
    medio_pago: MedioPago | None  # None: aún no hay pago
    pagado: bool
    fecha_emision: datetime  # con zona horaria; se muestra en hora de Lima
    nivel: str | None = None  # el nivel que eligió el apoderado; None: en revisión
    dias: str | None = None
    uniforme_centimos: int = 0  # 0: no compró uniforme
    talla_uniforme: str | None = None

    def __post_init__(self) -> None:
        if self.fecha_emision.tzinfo is None:
            raise ValueError("fecha_emision debe tener zona horaria.")
        if min(self.matricula_centimos, self.plan_centimos, self.uniforme_centimos) < 0:
            raise ValueError("Los montos no pueden ser negativos.")

    @property
    def total_centimos(self) -> int:
        return self.matricula_centimos + self.plan_centimos + self.uniforme_centimos


def nota_dias(datos: DatosComprobante) -> str:
    """Los días y el nivel si ya se asignaron; si no, cuándo se asignan."""
    if datos.dias and datos.nivel:
        return f"Días de entrenamiento: {datos.dias.lower()} (nivel {datos.nivel})."
    return NOTA_DIAS


def formato_soles(centimos: int) -> str:
    """3000 → "S/ 30.00"; 170000 → "S/ 1,700.00"."""
    return f"S/ {centimos // 100:,}.{centimos % 100:02d}"


def _estilos() -> dict[str, ParagraphStyle]:
    base = ParagraphStyle("base", fontName="Helvetica", fontSize=9.5, leading=12)
    return {
        "marca": ParagraphStyle(
            "marca",
            parent=base,
            fontName="Helvetica-Bold",
            fontSize=17,
            leading=20,
            alignment=TA_CENTER,
        ),
        "subtitulo": ParagraphStyle("subtitulo", parent=base, textColor=_GRIS, alignment=TA_CENTER),
        "etiqueta": ParagraphStyle("etiqueta", parent=base, textColor=_GRIS, fontSize=8.5),
        "valor": ParagraphStyle("valor", parent=base, fontName="Helvetica-Bold"),
        "estado": ParagraphStyle(
            "estado",
            parent=base,
            fontName="Helvetica-Bold",
            fontSize=13,
            leading=16,
            textColor=colors.white,
            alignment=TA_CENTER,
        ),
        "nota": ParagraphStyle("nota", parent=base, fontSize=8.5, leading=11),
        "pie": ParagraphStyle(
            "pie", parent=base, fontSize=7.5, leading=9.5, textColor=_GRIS, alignment=TA_CENTER
        ),
    }


def _texto(valor: str) -> str:
    """Escapa el texto para los párrafos de ReportLab (usan un marcado tipo XML)."""
    return valor.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def generar_comprobante_pdf(datos: DatosComprobante) -> bytes:
    estilos = _estilos()
    emision = datos.fecha_emision.astimezone(ZONA_LIMA)
    ancho_util = ANCHO_PAGINA - 2 * MARGEN

    talla = f" (talla {datos.talla_uniforme})" if datos.talla_uniforme else ""
    filas = [
        ("Código", datos.codigo),
        ("Alumno", datos.alumno),
        ("DNI", datos.dni),
        ("Sede", datos.sede),
        ("Categoría", datos.categoria),
        ("Horario", f"{datos.hora_inicio:%H:%M} a {datos.hora_fin:%H:%M}"),
        ("Inicio de clases", f"{datos.fecha_inicio:%d/%m/%Y}"),
        # El padre ve de dónde sale el total (p. ej., S/ 35 + S/ 175 = S/ 210).
        ("Matrícula anual", formato_soles(datos.matricula_centimos)),
        (f"Plan {TEXTO_PLAN[datos.plan].lower()}", formato_soles(datos.plan_centimos)),
        *(
            [("Compra de uniforme", formato_soles(datos.uniforme_centimos) + talla)]
            if datos.uniforme_centimos
            else []
        ),
        ("Total", formato_soles(datos.total_centimos)),
        ("Medio de pago", TEXTO_MEDIO[datos.medio_pago] if datos.medio_pago else "—"),
    ]
    tabla = Table(
        [
            [Paragraph(etiqueta, estilos["etiqueta"]), Paragraph(_texto(valor), estilos["valor"])]
            for etiqueta, valor in filas
        ],
        colWidths=[ancho_util * 0.36, ancho_util * 0.64],
    )
    tabla.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LINEBELOW", (0, 0), (-1, -2), 0.5, _LINEA),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )

    texto_estado = "PAGADO" if datos.pagado else "PENDIENTE DE PAGO"
    estado = Table(
        [[Paragraph(texto_estado, estilos["estado"])]],
        colWidths=[ancho_util],
        style=TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), _VERDE if datos.pagado else _AMBAR),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        ),
    )

    nota = Table(
        [[Paragraph(f"<b>{_texto(nota_dias(datos))}</b>", estilos["nota"])]],
        colWidths=[ancho_util],
        style=TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.75, _LINEA),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f4f6f8")),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        ),
    )

    if datos.pagado:
        indicacion = "Presenta este comprobante en la academia para recoger el carné."
    else:
        indicacion = (
            "Este comprobante no acredita el pago. Cuando el pago se confirme, "
            "descárgalo de nuevo desde Mis inscripciones."
        )

    contenido = [
        Paragraph("Talentos AQP", estilos["marca"]),
        Paragraph("Academia de vóley · Comprobante de matrícula", estilos["subtitulo"]),
        Spacer(1, 5 * mm),
        estado,
        Spacer(1, 4 * mm),
        tabla,
        Spacer(1, 4 * mm),
        nota,
        Spacer(1, 4 * mm),
        Paragraph(indicacion, estilos["pie"]),
        Spacer(1, 2 * mm),
        Paragraph(f"Emitido el {emision:%d/%m/%Y %H:%M} (hora de Lima)", estilos["pie"]),
    ]

    salida = BytesIO()
    documento = SimpleDocTemplate(
        salida,
        pagesize=(ANCHO_PAGINA, ALTO_PAGINA),
        leftMargin=MARGEN,
        rightMargin=MARGEN,
        topMargin=MARGEN,
        bottomMargin=MARGEN,
        title=f"Comprobante de matrícula {datos.codigo}",
        author="Talentos AQP",
        subject="Comprobante de matrícula",
    )
    documento.build(contenido)
    return salida.getvalue()


def datos_de_ejemplo(ahora: datetime | None = None) -> DatosComprobante:
    """Datos ficticios para ver el diseño (endpoint de desarrollo)."""
    return DatosComprobante(
        codigo="INS-0123",
        alumno="Ana Lucía Pérez Quispe",
        dni="71234512",
        sede="Don Bosco",
        categoria="Señoritas 13–17",
        hora_inicio=time(8, 0),
        hora_fin=time(9, 30),
        fecha_inicio=date(2027, 3, 1),
        plan=Plan.MENSUAL,
        matricula_centimos=3500,
        plan_centimos=17500,
        medio_pago=MedioPago.YAPE_PASARELA,
        pagado=True,
        fecha_emision=ahora or datetime.now(ZONA_LIMA),
    )
