"""Periodo de inscripciones editable desde el panel admin y datos del pago manual.

Antes el periodo solo se creaba con ``cargar_periodo`` y no se podía corregir sin SQL.
"""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import NoEncontrado, PeriodoInvalido
from app.modules.inscripciones import repository
from app.modules.inscripciones.models import Periodo
from app.modules.inscripciones.models.enums import EstadoInscripcion
from app.modules.inscripciones.pasarela import pago_en_linea_disponible
from app.modules.inscripciones.schemas import PagoManualDatos, PeriodoAdmin, PeriodoEntrada, Sitio
from app.modules.inscripciones.service import fecha_de_inicio, hoy_en_lima

# Inscripciones que todavía esperan su primer día: se les mueve la fecha si cambia el inicio.
# Una matriculada cuya fecha ya pasó (ya asiste) conserva su fecha: la mueve _REPROGRAMABLES
# solo si el inicio de clases sigue en el futuro.
_REPROGRAMABLES = (
    EstadoInscripcion.PENDIENTE_PAGO,
    EstadoInscripcion.EN_REVISION,
)


def _vigente(db: Session) -> Periodo:
    periodo = repository.periodo_vigente(db)
    if periodo is None:
        raise NoEncontrado("Todavía no hay un periodo de inscripciones.")
    return periodo


def obtener_periodo(db: Session) -> PeriodoAdmin:
    return PeriodoAdmin.model_validate(_vigente(db), from_attributes=True)


def cambiar_periodo(db: Session, datos: PeriodoEntrada) -> PeriodoAdmin:
    """Cambia fechas y apertura del periodo vigente.

    Si cambia el inicio de clases, las inscripciones activas que tenían como primer día el
    inicio anterior pasan al nuevo (sale en el comprobante); también las matriculadas, pero
    solo si el inicio anterior aún no llegó (las que ya asisten conservan su fecha). La fecha
    de corte solo afecta a las inscripciones nuevas: las ya hechas conservan su categoría. Los
    minutos de reserva, a las capturas que se suban desde ahora (C-19).
    """
    if datos.fecha_fin <= datos.fecha_inicio_clases:
        raise PeriodoInvalido("La fecha de fin debe ser posterior al inicio de clases.")
    periodo = _vigente(db)
    inicio_anterior = periodo.fecha_inicio_clases
    periodo.fecha_inicio_clases = datos.fecha_inicio_clases
    periodo.fecha_corte_edad = datos.fecha_corte_edad
    periodo.fecha_fin = datos.fecha_fin
    periodo.minutos_reserva = datos.minutos_reserva
    periodo.inscripciones_abiertas = datos.inscripciones_abiertas
    try:
        db.flush()
    except IntegrityError as error:
        raise PeriodoInvalido() from error

    if inicio_anterior != datos.fecha_inicio_clases:
        hoy = hoy_en_lima()
        estados = (
            (*_REPROGRAMABLES, EstadoInscripcion.MATRICULADA)
            if inicio_anterior >= hoy
            else _REPROGRAMABLES
        )
        repository.mover_fecha_de_inicio(
            db, periodo.id, inicio_anterior, estados, fecha_de_inicio(periodo, hoy)
        )
    return PeriodoAdmin.model_validate(periodo, from_attributes=True)


def datos_pago_manual() -> PagoManualDatos:
    ajustes = get_settings()
    return PagoManualDatos(
        titular=ajustes.pago_titular or None,
        yape=ajustes.pago_yape or None,
        banco=ajustes.pago_banco or None,
        cuenta=ajustes.pago_cuenta or None,
        cci=ajustes.pago_cci or None,
        pago_en_linea=pago_en_linea_disponible(),
    )


def datos_del_sitio() -> Sitio:
    """Lo que el sitio puede ofrecer, sin revelar a dónde se paga ni ningún secreto."""
    ajustes = get_settings()
    return Sitio(
        whatsapp=ajustes.contacto_whatsapp,
        pago_en_linea=pago_en_linea_disponible(),
        pago_manual=bool(ajustes.pago_yape or ajustes.pago_cuenta or ajustes.pago_cci),
    )
