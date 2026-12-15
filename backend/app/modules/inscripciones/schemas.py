"""Esquemas de la API de inscripciones (diseño de la solución §5).

La forma de las respuestas es la que ya usa el frontend
(``frontend/src/features/inscripciones/tipos.ts``): mismos nombres de campos, montos en
céntimos, horas "HH:MM" y fechas ISO. Si algo cambia aquí, se cambia también allá.
"""

from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.modules.inscripciones.models.enums import EstadoInscripcion, Parentesco, Plan, Sexo

Hora = Annotated[str, StringConstraints(pattern=r"^\d{2}:\d{2}$")]  # "08:00", hora de Lima
Turno = Literal["manana", "tarde"]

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


class DiasNivel(BaseModel):
    codigo: str  # "MJS"
    nombre: str  # "Martes, jueves y sábado"


class NivelOferta(BaseModel):
    id: int
    nombre: str
    orden: int
    dias: DiasNivel


class FranjaOferta(BaseModel):
    id: int
    sede_id: int
    categoria_id: int
    hora_inicio: Hora
    hora_fin: Hora
    turno: Turno
    cupos_libres: int


class Oferta(BaseModel):
    periodo: PeriodoOferta
    tarifas: TarifasOferta
    sedes: list[SedeOferta]
    categorias: list[CategoriaOferta]
    niveles: list[NivelOferta]
    franjas: list[FranjaOferta]


class Sugerencias(BaseModel):
    edad: int  # a la fecha de corte del periodo
    categoria: CategoriaOferta | None  # None = no hay categoría para esa edad y sexo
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


class ConsentimientoEntrada(BaseModel):
    model_config = ConfigDict(extra="forbid")

    parentesco: Parentesco
    declara_representacion: Literal[True]
    version: Annotated[str, StringConstraints(max_length=10)]


class NuevaInscripcion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    alumno: AlumnoNuevo
    franja_id: int
    plan: Plan
    consentimiento: ConsentimientoEntrada


class AlumnoInscripcion(BaseModel):
    nombres: str
    apellidos: str
    dni_enmascarado: str  # "7•••••12": el DNI completo no sale en los listados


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
    monto_total_centimos: int
    fecha_inicio: date  # primer día; para alumnos nuevos, el del examen
    reserva_expira_en: datetime
    motivo_anulacion: str | None
