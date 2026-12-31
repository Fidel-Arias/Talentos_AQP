"""Esquemas de la API de inscripciones (diseño de la solución §5).

La forma de las respuestas es la que ya usa el frontend
(``frontend/src/features/inscripciones/tipos.ts``): mismos nombres de campos, montos en
céntimos, horas "HH:MM" y fechas ISO. Si algo cambia aquí, se cambia también allá.
"""

from datetime import date, datetime
from typing import Annotated, Literal, Self
from zoneinfo import ZoneInfo

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.modules.auth.schemas import Contrasena, Correo, RegistroEntrada, Telefono
from app.modules.inscripciones.models.enums import (
    Concepto,
    EstadoInscripcion,
    EstadoPago,
    MedioPago,
    Parentesco,
    Plan,
    Sexo,
    TallaUniforme,
)

# "08:00", hora de Lima: de 00:00 a 23:59. Solo dígitos ASCII (``\d`` aceptaría otros alfabetos).
Hora = Annotated[str, StringConstraints(pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")]
Turno = Literal["manana", "tarde", "noche"]

# --- Oferta (público) -------------------------------------------------------------------


class PeriodoOferta(BaseModel):
    nombre: str
    fecha_inicio_clases: date
    fecha_corte_edad: date
    minutos_reserva: int
    inscripciones_abiertas: bool


class TarifasOferta(BaseModel):
    """Precios vigentes en céntimos. None = la academia aún no lo definió."""

    matricula: int
    mensual: int
    semestral: int | None
    anual: int | None
    uniforme: int | None


class SedeOferta(BaseModel):
    id: int
    nombre: str
    direccion: str | None


class CategoriaOferta(BaseModel):
    id: int
    nombre: str
    edad_min: int
    edad_max: int
    sexo: Sexo | None  # None = mixta
    edad_min_femenino: int | None = None  # mixta con otra edad mínima para mujeres


class DiasNivel(BaseModel):
    codigo: str  # "MJS"
    nombre: str  # "Martes, jueves y sábado"


class NivelOferta(BaseModel):
    id: int
    nombre: str
    orden: int
    dias: DiasNivel


class HorarioOferta(BaseModel):
    """Grupo de días de una franja. El nivel que elige el apoderado decide cuál le toca."""

    id: int
    dias: DiasNivel
    cupos_libres: int


class FranjaOferta(BaseModel):
    id: int
    sede_id: int
    categoria_id: int
    hora_inicio: Hora
    hora_fin: Hora
    turno: Turno
    cupos_libres: int  # de toda la franja (suma de sus horarios)
    horarios: list[HorarioOferta]


class Oferta(BaseModel):
    periodo: PeriodoOferta
    tarifas: TarifasOferta
    sedes: list[SedeOferta]
    categorias: list[CategoriaOferta]
    niveles: list[NivelOferta]
    franjas: list[FranjaOferta]


class Sugerencias(BaseModel):
    edad: int  # a la fecha de corte del periodo
    # Todas las que admiten esa edad y sexo (vacía = no hay categoría). Pueden ser varias:
    # p. ej., a los 7 años, "Niños 6–9" en la mañana y "Niños 6–11" en la tarde.
    categorias: list[CategoriaOferta]
    franjas: list[FranjaOferta]  # compatibles y con cupo


# --- Inscripción ------------------------------------------------------------------------

Texto100 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class AlumnoNuevo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nombres: Texto100
    apellidos: Texto100
    dni: Annotated[str, StringConstraints(pattern=r"^[0-9]{8}$")]
    fecha_nacimiento: date
    sexo: Sexo


class AlumnoAdminNuevo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nombres: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] | None = None
    apellidos: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] | None = (
        None
    )
    dni: Annotated[str, StringConstraints(pattern=r"^[0-9]{8}$")] | None = None
    fecha_nacimiento: date | None = None
    sexo: Sexo | None = None

    @model_validator(mode="after")
    def _al_menos_un_dato(self) -> Self:
        if not any((self.nombres, self.apellidos, self.dni, self.fecha_nacimiento, self.sexo)):
            raise ValueError("Completa al menos un dato del alumno.")
        return self


class ConsentimientoEntrada(BaseModel):
    model_config = ConfigDict(extra="forbid")

    parentesco: Parentesco
    declara_representacion: Literal[True]
    version: Annotated[str, StringConstraints(max_length=10)]


class NuevaInscripcion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    alumno: AlumnoNuevo
    franja_id: int
    # El apoderado elige el nivel; sus días deciden el horario y el cupo que se reserva.
    # El examen del primer día puede corregirlo (el admin reasigna en el panel).
    nivel_id: int
    plan: Plan
    # Con talla, compra el uniforme y se suma su tarifa; None: ya lo tiene.
    talla_uniforme: TallaUniforme | None = None
    consentimiento: ConsentimientoEntrada


class NuevaInscripcionAdmin(BaseModel):
    model_config = ConfigDict(extra="forbid")

    alumno: AlumnoAdminNuevo
    franja_id: int
    nivel_id: int
    plan: Plan
    talla_uniforme: TallaUniforme | None = None
    consentimiento: ConsentimientoEntrada | None = None


class AlumnoInscripcion(BaseModel):
    nombres: str | None
    apellidos: str | None
    dni_enmascarado: str | None  # "7•••••12": el DNI completo no sale en los listados


class CapturaResumen(BaseModel):
    """Captura del pago subida por el apoderado (cambio C-17), sin la imagen."""

    id: int
    subida_en: datetime
    # Solo para el admin: la misma imagen está en otra inscripción.
    repetida: bool = False


class InscripcionRespuesta(BaseModel):
    id: int
    codigo: str  # "INS-0123", para el mensaje del Yape directo
    periodo: str
    alumno: AlumnoInscripcion
    sede: str
    categoria: str
    hora_inicio: Hora
    hora_fin: Hora
    plan: Plan
    estado: EstadoInscripcion
    nivel: str | None
    dias: str | None  # "Martes, jueves y sábado" cuando ya tiene horario
    monto_matricula_centimos: int
    monto_plan_centimos: int
    monto_uniforme_centimos: int  # 0 = no compró uniforme
    talla_uniforme: TallaUniforme | None
    monto_total_centimos: int
    fecha_inicio: date  # primer día; para alumnos nuevos, el del examen
    reserva_expira_en: datetime
    motivo_anulacion: str | None
    capturas: list[CapturaResumen] = []


# --- Panel admin (VG-11) ----------------------------------------------------------------

MedioManual = Literal[
    MedioPago.YAPE_DIRECTO,
    MedioPago.TRANSFERENCIA,
    MedioPago.EFECTIVO,
    MedioPago.PLIN,
]  # MEDIOS_MANUALES


class ApoderadoAdmin(BaseModel):
    nombres: str
    apellidos: str
    correo: str
    telefono: str | None


class PagoAdmin(BaseModel):
    medio: MedioPago
    estado: EstadoPago
    monto_confirmado_centimos: int | None
    numero_operacion: str | None
    fecha_operacion: date | None
    aprobado_en: datetime | None
    mp_payment_id: str | None
    motivo_devolucion: str | None


class InscripcionAdmin(InscripcionRespuesta):
    """Lo que ve el apoderado, más lo que necesita la secretaria."""

    franja_id: int
    horario_id: int | None
    apoderado: ApoderadoAdmin
    pago: PagoAdmin | None
    # Pagos de Mercado Pago que la academia debe revisar (el frontend: "Pago por revisar"):
    # los aprobados que no se pudieron aplicar (``por_devolver``) y los ya aplicados que
    # Mercado Pago revirtió (contracargo, reembolso o disputa; ``aprobado`` con motivo).
    pagos_por_devolver: list[PagoAdmin]


class PaginaInscripciones(BaseModel):
    items: list[InscripcionAdmin]
    total: int
    pagina: int
    por_pagina: int


class CapturasPendientes(BaseModel):
    """Inscripciones con captura del pago y sin pago registrado (aviso del panel, VG-35)."""

    total: int


class PagoManualEntrada(BaseModel):
    model_config = ConfigDict(extra="forbid")

    medio: MedioManual
    numero_operacion: (
        Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z0-9]{6,20}$")]
        | None
    ) = None
    fecha_operacion: date
    monto_centimos: Annotated[int, Field(gt=0)]

    @model_validator(mode="after")
    def _operacion_por_medio(self) -> Self:
        if self.medio != MedioPago.EFECTIVO and self.numero_operacion is None:
            raise ValueError("El número de operación es obligatorio para Yape o transferencia.")
        if self.medio == MedioPago.EFECTIVO and self.numero_operacion is not None:
            raise ValueError("El efectivo no lleva número de operación.")
        return self

    @field_validator("fecha_operacion")
    @classmethod
    def _no_futura(cls, valor: date) -> date:
        if valor > datetime.now(ZoneInfo("America/Lima")).date():
            raise ValueError("La fecha de operación no puede ser futura.")
        return valor


class InscripcionAdminEntrada(BaseModel):
    model_config = ConfigDict(extra="forbid")

    apoderado: RegistroEntrada | None = None
    inscripcion: NuevaInscripcionAdmin
    incompleta: bool = False
    resultado: Literal["pagada", "anulada"]
    pago: PagoManualEntrada | None = None
    motivo_anulacion: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
        | None
    ) = None

    @model_validator(mode="after")
    def _datos_segun_resultado(self) -> Self:
        if not self.incompleta:
            alumno = self.inscripcion.alumno
            if (
                self.apoderado is None
                or alumno.nombres is None
                or alumno.apellidos is None
                or alumno.dni is None
                or alumno.fecha_nacimiento is None
                or alumno.sexo is None
                or self.inscripcion.consentimiento is None
            ):
                raise ValueError("El registro normal requiere todos los datos obligatorios.")
        if self.resultado == "pagada" and (self.pago is None or self.motivo_anulacion is not None):
            raise ValueError("Para una inscripción pagada, registra el pago y no incluyas motivo.")
        if self.resultado == "anulada" and (self.pago is not None or not self.motivo_anulacion):
            raise ValueError("Para anular, indica el motivo y no incluyas pago.")
        return self


class AlumnoAdminCompletar(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nombres: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] | None = None
    apellidos: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] | None = (
        None
    )
    dni: Annotated[str, StringConstraints(pattern=r"^[0-9]{8}$")] | None = None
    fecha_nacimiento: date | None = None
    sexo: Sexo | None = None


class ApoderadoAdminCompletar(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nombres: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] | None = None
    apellidos: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] | None = (
        None
    )
    correo: Correo | None = None
    telefono: Telefono | None = None
    contrasena: Contrasena | None = None


class CompletarInscripcionAdmin(BaseModel):
    model_config = ConfigDict(extra="forbid")

    alumno: AlumnoAdminCompletar
    apoderado: ApoderadoAdminCompletar | None = None


class AnulacionEntrada(BaseModel):
    model_config = ConfigDict(extra="forbid")

    motivo: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]


class RetiroHistorialEntrada(BaseModel):
    model_config = ConfigDict(extra="forbid")

    motivo: Literal["reserva_vencida", "matricula_duplicada"]


class HorarioEntrada(BaseModel):
    """El horario determina la sede y la franja; el nivel se pide porque ``matriculada`` lo exige
    (ck_inscripciones_matriculada) y sus días deben ser los del horario."""

    model_config = ConfigDict(extra="forbid")

    horario_id: int
    nivel_id: int


class TarifaAdmin(BaseModel):
    id: int
    concepto: Concepto
    monto_centimos: int
    vigente_desde: date
    vigente_hasta: date | None


class TarifaEntrada(BaseModel):
    """Nuevo precio de un concepto desde una fecha; el anterior se cierra el día previo."""

    model_config = ConfigDict(extra="forbid")

    concepto: Concepto
    monto_centimos: Annotated[int, Field(gt=0)]
    vigente_desde: date


class HorarioAdmin(BaseModel):
    id: int
    dias: DiasNivel
    activo: bool
    canchas: list[int]  # ids de las canchas de la sede que usa
    cupos: int  # capacidad: suma de sus canchas (15 cada una)
    ocupados: int  # inscripciones que ya ocupan cupo en este horario


class FranjaAdminRespuesta(BaseModel):
    id: int
    sede_id: int
    sede: str
    categoria_id: int
    categoria: str
    hora_inicio: Hora
    hora_fin: Hora
    activa: bool
    horarios: list[HorarioAdmin]


class FranjaEntrada(BaseModel):
    """Cambios de una franja: lo que no se envía no cambia."""

    model_config = ConfigDict(extra="forbid")

    activa: bool | None = None
    hora_inicio: Hora | None = None
    hora_fin: Hora | None = None


class NuevaFranja(BaseModel):
    """Franja nueva: se crea con un horario por grupo de días, en las canchas elegidas."""

    model_config = ConfigDict(extra="forbid")

    sede_id: int
    categoria_id: int
    hora_inicio: Hora
    hora_fin: Hora
    canchas: Annotated[list[int], Field(min_length=1)]


class HorarioCanchasEntrada(BaseModel):
    """Canchas de un horario (definen su cupo) y si está activo."""

    model_config = ConfigDict(extra="forbid")

    canchas: Annotated[list[int], Field(min_length=1)] | None = None
    activo: bool | None = None


class CategoriaEntrada(BaseModel):
    """Categoría nueva o cambio de una: nombre, edades (en la fecha de corte) y sexo."""

    model_config = ConfigDict(extra="forbid")

    nombre: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=60)]
    edad_min: Annotated[int, Field(ge=3, le=99)]
    edad_max: Annotated[int, Field(ge=3, le=99)]
    sexo: Sexo | None = None  # None = mixta
    # Mixta con otra edad mínima para mujeres (noche: damas desde 18).
    edad_min_femenino: Annotated[int, Field(ge=3, le=99)] | None = None

    @model_validator(mode="after")
    def _edad_min_femenino(self) -> Self:
        if self.edad_min_femenino is not None and self.edad_min_femenino < self.edad_min:
            raise ValueError("La edad mínima para mujeres no puede ser menor que la mínima.")
        return self


class CanchaAdmin(BaseModel):
    id: int
    sede_id: int
    nombre: str
    capacidad: int
    activa: bool


class Sitio(BaseModel):
    """Público: contacto y formas de pago que ofrece el sitio. Sin datos de pago ni secretos."""

    whatsapp: str | None
    pago_en_linea: bool
    pago_manual: bool


class PagoManualDatos(BaseModel):
    """Dónde yapear o transferir (RF-11). ``None`` = no configurado en el servidor."""

    titular: str | None
    yape: str | None
    banco: str | None
    cuenta: str | None
    cci: str | None
    # True solo con el token y el secreto del webhook de Mercado Pago configurados (sin
    # exponerlos): si falta alguno, el apoderado no puede pagar en línea.
    pago_en_linea: bool


class PeriodoAdmin(BaseModel):
    id: int
    nombre: str
    fecha_inicio_clases: date
    fecha_corte_edad: date
    fecha_fin: date
    minutos_reserva: int
    inscripciones_abiertas: bool


class PeriodoEntrada(BaseModel):
    """Cambios del periodo vigente desde el panel (P-15, pestaña Periodo)."""

    model_config = ConfigDict(extra="forbid")

    fecha_inicio_clases: date
    fecha_corte_edad: date
    fecha_fin: date
    # Cuánto se mantiene el cupo desde la primera captura, mientras la academia revisa el pago
    # (C-19; el plazo para pagar es el mismo día). El CHECK: de 10 minutos a 48 horas.
    minutos_reserva: Annotated[int, Field(ge=10, le=2880)]
    inscripciones_abiertas: bool


class PreferenciaPago(BaseModel):
    """Dónde pagar: la URL de Checkout Pro a la que se redirige al apoderado."""

    init_point: str
