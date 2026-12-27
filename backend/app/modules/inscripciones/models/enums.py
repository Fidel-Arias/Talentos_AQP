"""Valores permitidos de los campos de estado y de tipo (diseño de datos v0.2, §3 y §4.3).

Cada lista es un ``StrEnum``: de aquí salen los CHECK, los índices parciales y las
consultas. Agregar un valor = editar el enum + migración manual, porque
``alembic revision --autogenerate`` no detecta cambios en CHECK ni en el WHERE de un
índice parcial.
"""

from collections.abc import Iterable
from enum import StrEnum


def en_sql(valores: Iterable[StrEnum]) -> str:
    """Lista SQL para ``IN (...)``: ``'a', 'b'``."""
    return ", ".join(f"'{v.value}'" for v in valores)


class Sexo(StrEnum):
    FEMENINO = "F"
    MASCULINO = "M"


class Concepto(StrEnum):
    MATRICULA = "matricula"
    MENSUAL = "mensual"
    SEMESTRAL = "semestral"
    ANUAL = "anual"
    UNIFORME = "uniforme"


class TallaUniforme(StrEnum):
    T12 = "12"
    T14 = "14"
    T16 = "16"
    S = "S"
    M = "M"
    L = "L"
    XL = "XL"


class Plan(StrEnum):
    MENSUAL = "mensual"
    SEMESTRAL = "semestral"
    ANUAL = "anual"


class Parentesco(StrEnum):
    MADRE = "madre"
    PADRE = "padre"
    TUTOR = "tutor"
    # El propio alumno, mayor de edad, que se inscribe con su cuenta (Varones 18+).
    TITULAR = "titular"


class EstadoInscripcion(StrEnum):
    PENDIENTE_PAGO = "pendiente_pago"
    PENDIENTE_EXAMEN = "pendiente_examen"
    MATRICULADA = "matriculada"
    VENCIDA = "vencida"
    EN_REVISION = "en_revision"
    ANULADA = "anulada"


# Estados que ocupan la matrícula del alumno en el periodo (ux_inscripcion_activa).
ESTADOS_ACTIVOS = (
    EstadoInscripcion.PENDIENTE_PAGO,
    EstadoInscripcion.PENDIENTE_EXAMEN,
    EstadoInscripcion.MATRICULADA,
    EstadoInscripcion.EN_REVISION,
)

# Estados que ya pagaron y ocupan cupo sin depender del vencimiento de la reserva (§4.5).
ESTADOS_PAGADOS = (
    EstadoInscripcion.PENDIENTE_EXAMEN,
    EstadoInscripcion.MATRICULADA,
    EstadoInscripcion.EN_REVISION,
)


class MedioPago(StrEnum):
    YAPE_PASARELA = "yape_pasarela"
    TARJETA_PASARELA = "tarjeta_pasarela"
    YAPE_DIRECTO = "yape_directo"
    PLIN = "plin"
    EFECTIVO = "efectivo"
    # Pedido del cliente para la Entrega 1 (Jira VG-5).
    TRANSFERENCIA = "transferencia"


# Medios registrados por la academia; efectivo no requiere número de operación.
MEDIOS_MANUALES = (
    MedioPago.YAPE_DIRECTO,
    MedioPago.TRANSFERENCIA,
    MedioPago.EFECTIVO,
    MedioPago.PLIN,
)


class EstadoPago(StrEnum):
    PENDIENTE = "pendiente"
    APROBADO = "aprobado"
    RECHAZADO = "rechazado"
    POR_DEVOLVER = "por_devolver"
    DEVUELTO = "devuelto"
