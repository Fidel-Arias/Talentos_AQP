"""Consultas de inscripciones. Solo acceso a datos: las reglas están en service.py."""

from collections.abc import Sequence
from datetime import date, datetime, time
from typing import NamedTuple

from sqlalchemy import ColumnElement, DateTime, and_, func, or_, select, update
from sqlalchemy.orm import Session, aliased

from app.modules.inscripciones.models import (
    Alumno,
    Cancha,
    Categoria,
    Consentimiento,
    Franja,
    GrupoDias,
    Horario,
    HorarioCancha,
    Inscripcion,
    Nivel,
    Periodo,
    Sede,
    Tarifa,
)
from app.modules.inscripciones.models.enums import (
    ESTADOS_ACTIVOS,
    ESTADOS_PAGADOS,
    EstadoInscripcion,
)

# --- Periodo, catálogo y tarifas ----------------------------------------------------------


def periodo_vigente(db: Session) -> Periodo | None:
    """El periodo con inscripciones abiertas; si no hay, el más reciente (para la landing)."""
    return db.scalars(
        select(Periodo)
        .order_by(Periodo.inscripciones_abiertas.desc(), Periodo.fecha_inicio_clases.desc())
        .limit(1)
    ).first()


def tarifas_vigentes(db: Session, hoy: date) -> dict[str, int]:
    filas = db.execute(
        select(Tarifa.concepto, Tarifa.monto_centimos).where(
            Tarifa.vigente_desde <= hoy,
            or_(Tarifa.vigente_hasta.is_(None), Tarifa.vigente_hasta >= hoy),
        )
    )
    return {concepto: monto for concepto, monto in filas}


def sedes_activas(db: Session) -> Sequence[Sede]:
    return db.scalars(select(Sede).where(Sede.activa).order_by(Sede.id)).all()


def categorias(db: Session) -> Sequence[Categoria]:
    return db.scalars(select(Categoria).order_by(Categoria.edad_min, Categoria.id)).all()


def niveles_con_dias(db: Session) -> list[tuple[Nivel, GrupoDias]]:
    filas = db.execute(
        select(Nivel, GrupoDias)
        .join(GrupoDias, GrupoDias.id == Nivel.grupo_dias_id)
        .order_by(Nivel.orden)
    )
    return [(nivel, grupo) for nivel, grupo in filas]


def franjas_ofertadas(db: Session, categoria_id: int | None = None) -> Sequence[Franja]:
    """Franjas activas de sedes activas."""
    consulta = (
        select(Franja)
        .join(Sede, Sede.id == Franja.sede_id)
        .where(Franja.activa, Sede.activa)
        .order_by(Franja.sede_id, Franja.hora_inicio, Franja.id)
    )
    if categoria_id is not None:
        consulta = consulta.where(Franja.categoria_id == categoria_id)
    return db.scalars(consulta).all()


def franja_ofertada(db: Session, franja_id: int) -> Franja | None:
    return db.scalars(
        select(Franja)
        .join(Sede, Sede.id == Franja.sede_id)
        .where(Franja.id == franja_id, Franja.activa, Sede.activa)
    ).first()


def bloquear_franja(db: Session, franja_id: int) -> None:
    """``SELECT ... FOR UPDATE``: primer paso del orden franja → horario → inscripción (§4.4).

    Serializa las inscripciones de la misma franja hasta el COMMIT. Con READ COMMITTED,
    el conteo posterior ve las inscripciones que otras transacciones ya confirmaron.
    """
    db.execute(select(Franja.id).where(Franja.id == franja_id).with_for_update())


# --- Cupos (§4.5) -------------------------------------------------------------------------


def _ocupa_cupo() -> ColumnElement[bool]:
    """Pagadas, o pendientes de pago con la reserva aún vigente. Las vencidas no ocupan."""
    return or_(
        Inscripcion.estado.in_(ESTADOS_PAGADOS),
        and_(
            Inscripcion.estado == EstadoInscripcion.PENDIENTE_PAGO,
            Inscripcion.reserva_expira_en > func.now(),
        ),
    )


def capacidad_por_franja(db: Session, franja_ids: Sequence[int]) -> dict[int, int]:
    """Suma de la capacidad de las canchas activas de los horarios activos de cada franja."""
    filas = db.execute(
        select(Horario.franja_id, func.sum(Cancha.capacidad))
        .join(HorarioCancha, HorarioCancha.horario_id == Horario.id)
        .join(Cancha, Cancha.id == HorarioCancha.cancha_id)
        .where(Horario.franja_id.in_(franja_ids), Horario.activo, Cancha.activa)
        .group_by(Horario.franja_id)
    )
    return {franja_id: int(total) for franja_id, total in filas}


def ocupacion_por_franja(db: Session, periodo_id: int, franja_ids: Sequence[int]) -> dict[int, int]:
    filas = db.execute(
        select(Inscripcion.franja_id, func.count())
        .where(
            Inscripcion.periodo_id == periodo_id,
            Inscripcion.franja_id.in_(franja_ids),
            _ocupa_cupo(),
        )
        .group_by(Inscripcion.franja_id)
    )
    return {franja_id: total for franja_id, total in filas}


# --- Alumnos e inscripciones --------------------------------------------------------------


def alumno_por_dni(db: Session, dni: str) -> Alumno | None:
    return db.scalars(select(Alumno).where(Alumno.dni == dni)).first()


def vencer_reservas_del_alumno(db: Session, alumno_id: int, periodo_id: int) -> None:
    """Paso 1 del §4.4: una reserva vencida que la limpieza aún no marcó no bloquea el reintento."""
    db.execute(
        update(Inscripcion)
        .where(
            Inscripcion.alumno_id == alumno_id,
            Inscripcion.periodo_id == periodo_id,
            Inscripcion.estado == EstadoInscripcion.PENDIENTE_PAGO,
            Inscripcion.reserva_expira_en <= func.now(),
        )
        .values(estado=EstadoInscripcion.VENCIDA)
    )


def tiene_inscripcion_activa(db: Session, alumno_id: int, periodo_id: int) -> bool:
    return (
        db.scalar(
            select(Inscripcion.id).where(
                Inscripcion.alumno_id == alumno_id,
                Inscripcion.periodo_id == periodo_id,
                Inscripcion.estado.in_(ESTADOS_ACTIVOS),
            )
        )
        is not None
    )


def agregar(db: Session, *objetos: Alumno | Consentimiento | Inscripcion) -> None:
    db.add_all(objetos)
    db.flush()


def ahora(db: Session) -> datetime:
    """Hora de la base (inicio de la transacción), la misma que usan las consultas de cupo."""
    valor = db.scalar(select(func.now(type_=DateTime(timezone=True))))
    assert isinstance(valor, datetime)
    return valor


class DetalleInscripcion(NamedTuple):
    inscripcion: Inscripcion
    alumno: Alumno
    periodo: str
    sede: str
    categoria: str
    hora_inicio: time
    hora_fin: time
    nivel: str | None
    dias: str | None


def detalle_de_inscripciones(
    db: Session, apoderado_id: int, inscripcion_id: int | None = None
) -> list[DetalleInscripcion]:
    """Inscripciones del apoderado (filtro por dueño, §13), de la más nueva a la más vieja."""
    grupo = aliased(GrupoDias)
    consulta = (
        select(
            Inscripcion,
            Alumno,
            Periodo.nombre,
            Sede.nombre,
            Categoria.nombre,
            Franja.hora_inicio,
            Franja.hora_fin,
            Nivel.nombre,
            grupo.nombre,
        )
        .join(Alumno, Alumno.id == Inscripcion.alumno_id)
        .join(Periodo, Periodo.id == Inscripcion.periodo_id)
        .join(Franja, Franja.id == Inscripcion.franja_id)
        .join(Sede, Sede.id == Franja.sede_id)
        .join(Categoria, Categoria.id == Franja.categoria_id)
        .outerjoin(Nivel, Nivel.id == Inscripcion.nivel_id)
        .outerjoin(Horario, Horario.id == Inscripcion.horario_id)
        .outerjoin(grupo, grupo.id == Horario.grupo_dias_id)
        .where(Alumno.apoderado_id == apoderado_id)
        .order_by(Inscripcion.id.desc())
    )
    if inscripcion_id is not None:
        consulta = consulta.where(Inscripcion.id == inscripcion_id)
    return [DetalleInscripcion(*fila) for fila in db.execute(consulta)]
