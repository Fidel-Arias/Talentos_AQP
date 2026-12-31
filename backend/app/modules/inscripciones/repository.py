"""Consultas de inscripciones. Solo acceso a datos: las reglas están en service.py."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, time
from typing import Any, NamedTuple

from sqlalchemy import (
    ColumnElement,
    DateTime,
    Select,
    and_,
    delete,
    exists,
    func,
    or_,
    select,
    update,
)
from sqlalchemy.dialects.postgresql import insert as insertar_pg
from sqlalchemy.orm import Session, aliased, undefer

from app.modules.auth.models import Usuario
from app.modules.inscripciones.models import (
    Alumno,
    Cancha,
    CapturaPago,
    Categoria,
    Consentimiento,
    Franja,
    GrupoDias,
    Horario,
    HorarioCancha,
    Inscripcion,
    Nivel,
    Pago,
    Periodo,
    Sede,
    Tarifa,
    WebhookEvento,
)
from app.modules.inscripciones.models.enums import (
    ESTADOS_ACTIVOS,
    ESTADOS_PAGADOS,
    EstadoInscripcion,
    EstadoPago,
)

# --- Periodo, catálogo y tarifas ----------------------------------------------------------


def periodo_vigente(db: Session) -> Periodo | None:
    """El periodo con inscripciones abiertas; si no hay, el más reciente (para la landing)."""
    return db.scalars(
        select(Periodo)
        .order_by(Periodo.inscripciones_abiertas.desc(), Periodo.fecha_inicio_clases.desc())
        .limit(1)
    ).first()


def mover_fecha_de_inicio(
    db: Session,
    periodo_id: int,
    inicio_anterior: date,
    estados: Sequence[EstadoInscripcion],
    nueva_fecha: date,
) -> None:
    """Mueve el primer día de las inscripciones del periodo que lo tenían en ``inicio_anterior``."""
    db.execute(
        update(Inscripcion)
        .where(
            Inscripcion.periodo_id == periodo_id,
            Inscripcion.fecha_inicio == inicio_anterior,
            Inscripcion.estado.in_(estados),
        )
        .values(fecha_inicio=nueva_fecha)
    )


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


def franjas_ofertadas(db: Session, categoria_ids: Sequence[int] | None = None) -> Sequence[Franja]:
    """Franjas activas de sedes activas (opcionalmente, solo de esas categorías)."""
    consulta = (
        select(Franja)
        .join(Sede, Sede.id == Franja.sede_id)
        .where(Franja.activa, Sede.activa)
        .order_by(Franja.sede_id, Franja.hora_inicio, Franja.id)
    )
    if categoria_ids is not None:
        consulta = consulta.where(Franja.categoria_id.in_(categoria_ids))
    return db.scalars(consulta).all()


def franja_ofertada(db: Session, franja_id: int) -> Franja | None:
    return db.scalars(
        select(Franja)
        .join(Sede, Sede.id == Franja.sede_id)
        .where(Franja.id == franja_id, Franja.activa, Sede.activa)
    ).first()


def bloquear_sede(db: Session, sede_id: int) -> None:
    """Primer paso del orden sede → franja → horario → inscripción: el de los cambios del panel.

    Serializa los cambios de canchas y horas de una misma sede, para que dos cambios
    simultáneos no dejen una cancha en dos franjas a la vez (cada uno solo vería lo ya
    confirmado). Las inscripciones no toman este candado: siguen con franja → horario →
    inscripción. Toda transacción que toma varios candados los toma en ese orden, así que no
    se forman ciclos. ``FOR NO KEY UPDATE`` no estorba a quien solo referencia la sede.
    """
    db.execute(select(Sede.id).where(Sede.id == sede_id).with_for_update(key_share=True))


def sede_de_franja(db: Session, franja_id: int) -> int | None:
    return db.scalar(select(Franja.sede_id).where(Franja.id == franja_id))


def franja_y_sede_de_horario(db: Session, horario_id: int) -> tuple[int, int] | None:
    """(franja, sede) de un horario, sin bloquear: sirve para elegir qué bloquear primero."""
    fila = db.execute(
        select(Horario.franja_id, Franja.sede_id)
        .join(Franja, Franja.id == Horario.franja_id)
        .where(Horario.id == horario_id)
    ).first()
    return (fila[0], fila[1]) if fila else None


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


def capacidad_por_horario(db: Session, horario_ids: Sequence[int]) -> dict[int, int]:
    """Capacidad de las canchas activas de cada horario (p. ej., 2 canchas × 15 = 30)."""
    filas = db.execute(
        select(HorarioCancha.horario_id, func.sum(Cancha.capacidad))
        .join(Cancha, Cancha.id == HorarioCancha.cancha_id)
        .where(HorarioCancha.horario_id.in_(horario_ids), Cancha.activa)
        .group_by(HorarioCancha.horario_id)
    )
    return {horario_id: int(total) for horario_id, total in filas}


def ocupacion_por_horario(
    db: Session, periodo_id: int, horario_ids: Sequence[int]
) -> dict[int, int]:
    filas = db.execute(
        select(Inscripcion.horario_id, func.count())
        .where(
            Inscripcion.periodo_id == periodo_id,
            Inscripcion.horario_id.in_(horario_ids),
            _ocupa_cupo(),
        )
        .group_by(Inscripcion.horario_id)
    )
    return {horario_id: total for horario_id, total in filas if horario_id is not None}


def sin_horario_por_franja(
    db: Session, periodo_id: int, franja_ids: Sequence[int]
) -> dict[int, int]:
    """Inscripciones que ocupan cupo en la franja sin días asignados (hechas antes de elegir
    nivel). No se sabe en qué grupo de días entrenarán: cuentan en todos."""
    filas = db.execute(
        select(Inscripcion.franja_id, func.count())
        .where(
            Inscripcion.periodo_id == periodo_id,
            Inscripcion.franja_id.in_(franja_ids),
            Inscripcion.horario_id.is_(None),
            _ocupa_cupo(),
        )
        .group_by(Inscripcion.franja_id)
    )
    return {franja_id: total for franja_id, total in filas}


def horarios_activos(db: Session, franja_ids: Sequence[int]) -> list[tuple[Horario, GrupoDias]]:
    return [(h, g) for h, g in horarios_de_franjas(db, franja_ids) if h.activo]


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


def tiene_inscripcion_activa(
    db: Session, alumno_id: int, periodo_id: int, excluir_id: int | None = None
) -> bool:
    consulta = select(Inscripcion.id).where(
        Inscripcion.alumno_id == alumno_id,
        Inscripcion.periodo_id == periodo_id,
        Inscripcion.estado.in_(ESTADOS_ACTIVOS),
    )
    if excluir_id is not None:
        consulta = consulta.where(Inscripcion.id != excluir_id)
    return db.scalar(consulta.limit(1)) is not None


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
    apoderado: Usuario
    periodo: str
    sede: str
    categoria: str
    hora_inicio: time
    hora_fin: time
    nivel: str | None
    dias: str | None


@dataclass(frozen=True)
class FiltroInscripciones:
    """Filtros de la consulta de inscripciones. ``apoderado_id``: solo las de ese dueño."""

    apoderado_id: int | None = None
    inscripcion_id: int | None = None
    periodo_id: int | None = None
    sede_id: int | None = None
    franja_id: int | None = None
    nivel_id: int | None = None
    clasificacion_pago: str | None = None
    estado: EstadoInscripcion | None = None
    # Panel: con captura subida y sin pago registrado (cambio C-17).
    con_captura: bool = False
    incluir_anuladas: bool = True


def _condicion_estado(estado: EstadoInscripcion) -> ColumnElement[bool]:
    """Estado como lo ve el usuario: una reserva expirada que la limpieza aún no marcó
    ya es ``vencida`` (no ocupa cupo), aunque en la tabla siga en ``pendiente_pago``."""
    expirada = and_(
        Inscripcion.estado == EstadoInscripcion.PENDIENTE_PAGO,
        Inscripcion.reserva_expira_en <= func.now(),
    )
    if estado is EstadoInscripcion.VENCIDA:
        return or_(Inscripcion.estado == EstadoInscripcion.VENCIDA, expirada)
    if estado is EstadoInscripcion.PENDIENTE_PAGO:
        return and_(
            Inscripcion.estado == EstadoInscripcion.PENDIENTE_PAGO,
            Inscripcion.reserva_expira_en > func.now(),
        )
    return Inscripcion.estado == estado


def _filtrar[S: Select[*tuple[Any, ...]]](consulta: S, filtro: FiltroInscripciones) -> S:
    if filtro.apoderado_id is not None:
        consulta = consulta.where(Alumno.apoderado_id == filtro.apoderado_id)
    if filtro.inscripcion_id is not None:
        consulta = consulta.where(Inscripcion.id == filtro.inscripcion_id)
    if filtro.periodo_id is not None:
        consulta = consulta.where(Inscripcion.periodo_id == filtro.periodo_id)
    if filtro.sede_id is not None:
        consulta = consulta.where(Franja.sede_id == filtro.sede_id)
    if filtro.franja_id is not None:
        consulta = consulta.where(Inscripcion.franja_id == filtro.franja_id)
    if filtro.nivel_id is not None:
        consulta = consulta.where(Inscripcion.nivel_id == filtro.nivel_id)
    if filtro.clasificacion_pago == "pagado_sin_uniforme":
        consulta = consulta.where(
            Inscripcion.estado.in_(ESTADOS_PAGADOS), Inscripcion.monto_uniforme_centimos == 0
        )
    elif filtro.clasificacion_pago == "pagado_con_uniforme":
        consulta = consulta.where(
            Inscripcion.estado.in_(ESTADOS_PAGADOS), Inscripcion.monto_uniforme_centimos > 0
        )
    elif filtro.clasificacion_pago == "en_revision":
        consulta = consulta.where(Inscripcion.estado == EstadoInscripcion.EN_REVISION)
    elif filtro.clasificacion_pago == "vencida":
        consulta = consulta.where(_condicion_estado(EstadoInscripcion.VENCIDA))
    if filtro.estado is not None:
        consulta = consulta.where(_condicion_estado(filtro.estado))
    if filtro.con_captura:
        consulta = consulta.where(
            Inscripcion.estado.in_((EstadoInscripcion.PENDIENTE_PAGO, EstadoInscripcion.VENCIDA)),
            exists().where(CapturaPago.inscripcion_id == Inscripcion.id),
        )
    if not filtro.incluir_anuladas and filtro.estado is not EstadoInscripcion.ANULADA:
        consulta = consulta.where(Inscripcion.estado != EstadoInscripcion.ANULADA)
    return consulta


def tiene_pagos_o_capturas(db: Session, inscripcion_id: int) -> bool:
    """No permite retirar del historial registros con evidencia de pago asociada."""
    tiene_pago = db.scalar(select(exists().where(Pago.inscripcion_id == inscripcion_id)))
    tiene_captura = db.scalar(select(exists().where(CapturaPago.inscripcion_id == inscripcion_id)))
    return bool(tiene_pago or tiene_captura)


def buscar_inscripciones(
    db: Session,
    filtro: FiltroInscripciones,
    limite: int | None = None,
    desplazamiento: int = 0,
) -> list[DetalleInscripcion]:
    """Inscripciones con sus datos para mostrar, de la más nueva a la más vieja.

    Con ``con_captura``, por la fecha de su primera captura, de la más antigua a la más nueva
    (la que más espera se revisa primero, VG-35).

    La usan el apoderado (filtro por dueño, diseño de datos §13) y el panel admin.
    """
    grupo = aliased(GrupoDias)
    primera_captura = (
        select(func.min(CapturaPago.subida_en))
        .where(CapturaPago.inscripcion_id == Inscripcion.id)
        .scalar_subquery()
    )
    orden = (
        (primera_captura.asc(), Inscripcion.id.asc())
        if filtro.con_captura
        else (Inscripcion.id.desc(),)
    )
    consulta = (
        select(
            Inscripcion,
            Alumno,
            Usuario,
            Periodo.nombre,
            Sede.nombre,
            Categoria.nombre,
            Franja.hora_inicio,
            Franja.hora_fin,
            Nivel.nombre,
            grupo.nombre,
        )
        .join(Alumno, Alumno.id == Inscripcion.alumno_id)
        .join(Usuario, Usuario.id == Alumno.apoderado_id)
        .join(Periodo, Periodo.id == Inscripcion.periodo_id)
        .join(Franja, Franja.id == Inscripcion.franja_id)
        .join(Sede, Sede.id == Franja.sede_id)
        .join(Categoria, Categoria.id == Franja.categoria_id)
        .outerjoin(Nivel, Nivel.id == Inscripcion.nivel_id)
        .outerjoin(Horario, Horario.id == Inscripcion.horario_id)
        .outerjoin(grupo, grupo.id == Horario.grupo_dias_id)
        .order_by(*orden)
        .offset(desplazamiento)
        .limit(limite)
    )
    return [DetalleInscripcion._make(fila) for fila in db.execute(_filtrar(consulta, filtro))]


def contar_inscripciones(db: Session, filtro: FiltroInscripciones) -> int:
    consulta = (
        select(func.count())
        .select_from(Inscripcion)
        .join(Alumno, Alumno.id == Inscripcion.alumno_id)
        .join(Franja, Franja.id == Inscripcion.franja_id)
    )
    return db.scalar(_filtrar(consulta, filtro)) or 0


# --- Panel admin (VG-11) ------------------------------------------------------------------


def bloquear_inscripcion(db: Session, inscripcion_id: int) -> Inscripcion | None:
    """Último paso del orden franja → horario → inscripción (§4.4)."""
    return db.scalars(
        select(Inscripcion).where(Inscripcion.id == inscripcion_id).with_for_update()
    ).first()


def bloquear_horario(db: Session, horario_id: int) -> Horario | None:
    return db.scalars(select(Horario).where(Horario.id == horario_id).with_for_update()).first()


def capacidad_de_horario(db: Session, horario_id: int) -> int:
    total = db.scalar(
        select(func.coalesce(func.sum(Cancha.capacidad), 0))
        .select_from(HorarioCancha)
        .join(Cancha, Cancha.id == HorarioCancha.cancha_id)
        .where(HorarioCancha.horario_id == horario_id, Cancha.activa)
    )
    return int(total or 0)


def ocupacion_de_horario(
    db: Session, periodo_id: int, horario_id: int, excluir_inscripcion_id: int
) -> int:
    total = db.scalar(
        select(func.count()).where(
            Inscripcion.periodo_id == periodo_id,
            Inscripcion.horario_id == horario_id,
            Inscripcion.id != excluir_inscripcion_id,
            _ocupa_cupo(),
        )
    )
    return total or 0


def existe_operacion(db: Session, medio: str, numero_operacion: str | None) -> bool:
    return (
        db.scalar(
            select(Pago.id).where(Pago.medio == medio, Pago.numero_operacion == numero_operacion)
        )
        is not None
    )


def pagos_por_inscripcion(db: Session, inscripcion_ids: Sequence[int]) -> dict[int, Pago]:
    """El pago que se muestra de cada inscripción: el aprobado o, si no hay, el más reciente."""
    pagos = db.scalars(
        select(Pago)
        .where(Pago.inscripcion_id.in_(inscripcion_ids))
        .order_by((Pago.estado == EstadoPago.APROBADO).desc(), Pago.id.desc())
    )
    resultado: dict[int, Pago] = {}
    for pago in pagos:
        resultado.setdefault(pago.inscripcion_id, pago)
    return resultado


def agregar_pago(db: Session, pago: Pago) -> None:
    db.add(pago)
    db.flush()


def tarifas(db: Session) -> Sequence[Tarifa]:
    return db.scalars(select(Tarifa).order_by(Tarifa.concepto, Tarifa.vigente_desde.desc())).all()


def tarifa_abierta(db: Session, concepto: str) -> Tarifa | None:
    """La tarifa sin fecha de fin del concepto (la vigente o la programada más nueva)."""
    return db.scalars(
        select(Tarifa)
        .where(Tarifa.concepto == concepto, Tarifa.vigente_hasta.is_(None))
        .with_for_update()
    ).first()


def agregar_tarifa(db: Session, tarifa: Tarifa) -> None:
    db.add(tarifa)
    db.flush()


class FranjaAdmin(NamedTuple):
    franja: Franja
    sede: str
    categoria: str


def franjas_admin(db: Session) -> list[FranjaAdmin]:
    """Todas las franjas, también las inactivas."""
    filas = db.execute(
        select(Franja, Sede.nombre, Categoria.nombre)
        .join(Sede, Sede.id == Franja.sede_id)
        .join(Categoria, Categoria.id == Franja.categoria_id)
        .order_by(Sede.id, Franja.hora_inicio, Franja.id)
    )
    return [FranjaAdmin._make(fila) for fila in filas]


def canchas(db: Session) -> Sequence[Cancha]:
    return db.scalars(select(Cancha).order_by(Cancha.sede_id, Cancha.nombre)).all()


def canchas_por_horario(db: Session, horario_ids: Sequence[int]) -> dict[int, list[int]]:
    filas = db.execute(
        select(HorarioCancha.horario_id, HorarioCancha.cancha_id)
        .where(HorarioCancha.horario_id.in_(horario_ids))
        .order_by(HorarioCancha.cancha_id)
    )
    resultado: dict[int, list[int]] = {}
    for horario_id, cancha_id in filas:
        resultado.setdefault(horario_id, []).append(cancha_id)
    return resultado


def fijar_canchas(db: Session, horario_id: int, cancha_ids: Sequence[int]) -> None:
    db.execute(delete(HorarioCancha).where(HorarioCancha.horario_id == horario_id))
    db.add_all(HorarioCancha(horario_id=horario_id, cancha_id=c) for c in cancha_ids)
    db.flush()


class ChoqueDeCancha(NamedTuple):
    cancha: str
    dias: str  # "Lunes, miércoles y viernes"
    categoria: str  # de la otra franja
    hora_inicio: time  # de la otra franja
    hora_fin: time


def choque_de_cancha(db: Session, franja_id: int) -> ChoqueDeCancha | None:
    """Una cancha de la franja que otra franja ya usa en los mismos días y a horas que se cruzan.

    Solo cuentan franjas y horarios activos, de ambos lados. Las horas se cruzan cuando cada
    una empieza antes de que termine la otra: terminar a las 09:30 y empezar a las 09:30 no
    es cruzarse. Ve los cambios ya enviados con ``flush`` de esta transacción.
    """
    otra = aliased(Franja)
    horario_otra = aliased(Horario)
    cancha_otra = aliased(HorarioCancha)
    fila = db.execute(
        select(Cancha.nombre, GrupoDias.nombre, Categoria.nombre, otra.hora_inicio, otra.hora_fin)
        .select_from(Franja)
        .join(Horario, Horario.franja_id == Franja.id)
        .join(HorarioCancha, HorarioCancha.horario_id == Horario.id)
        .join(
            horario_otra,
            and_(
                horario_otra.grupo_dias_id == Horario.grupo_dias_id,
                horario_otra.franja_id != Franja.id,
            ),
        )
        .join(
            cancha_otra,
            and_(
                cancha_otra.horario_id == horario_otra.id,
                cancha_otra.cancha_id == HorarioCancha.cancha_id,
            ),
        )
        .join(otra, otra.id == horario_otra.franja_id)
        .join(Cancha, Cancha.id == HorarioCancha.cancha_id)
        .join(GrupoDias, GrupoDias.id == Horario.grupo_dias_id)
        .join(Categoria, Categoria.id == otra.categoria_id)
        .where(
            Franja.id == franja_id,
            Franja.activa,
            Horario.activo,
            horario_otra.activo,
            otra.activa,
            Franja.hora_inicio < otra.hora_fin,
            otra.hora_inicio < Franja.hora_fin,
        )
        .order_by(Cancha.nombre, GrupoDias.codigo, otra.hora_inicio)
        .limit(1)
    ).first()
    return ChoqueDeCancha._make(fila) if fila else None


def grupos_dias(db: Session) -> Sequence[GrupoDias]:
    return db.scalars(select(GrupoDias).order_by(GrupoDias.codigo)).all()


def horarios_de_franjas(db: Session, franja_ids: Sequence[int]) -> list[tuple[Horario, GrupoDias]]:
    filas = db.execute(
        select(Horario, GrupoDias)
        .join(GrupoDias, GrupoDias.id == Horario.grupo_dias_id)
        .where(Horario.franja_id.in_(franja_ids))
        .order_by(Horario.franja_id, GrupoDias.codigo)
    )
    return [(horario, grupo) for horario, grupo in filas]


def pagos_por_revisar(db: Session, inscripcion_ids: Sequence[int]) -> dict[int, list[Pago]]:
    """Los pagos de cada inscripción que la academia debe revisar, en una sola consulta.

    Son los ``por_devolver`` y los ``aprobado`` con ``motivo_devolucion`` (Mercado Pago los
    revirtió: contracargo, reembolso o disputa).
    """
    pagos = db.scalars(
        select(Pago)
        .where(
            Pago.inscripcion_id.in_(inscripcion_ids),
            or_(
                Pago.estado == EstadoPago.POR_DEVOLVER,
                and_(Pago.estado == EstadoPago.APROBADO, Pago.motivo_devolucion.is_not(None)),
            ),
        )
        .order_by(Pago.id)
    )
    resultado: dict[int, list[Pago]] = {}
    for pago in pagos:
        resultado.setdefault(pago.inscripcion_id, []).append(pago)
    return resultado


# --- Pagos de la pasarela y webhooks (VG-9) -----------------------------------------------


def pago_por_mp_id(db: Session, mp_payment_id: str) -> Pago | None:
    return db.scalars(select(Pago).where(Pago.mp_payment_id == mp_payment_id)).first()


def pago_de_inscripcion(db: Session, inscripcion_id: int, estado: EstadoPago) -> Pago | None:
    return db.scalars(
        select(Pago).where(Pago.inscripcion_id == inscripcion_id, Pago.estado == estado).limit(1)
    ).first()


def registrar_evento(
    db: Session, evento_id: str, tipo: str, mp_payment_id: str, payload: dict[str, Any]
) -> None:
    """``INSERT ... ON CONFLICT DO NOTHING``: un evento repetido no falla ni se duplica."""
    db.execute(
        insertar_pg(WebhookEvento)
        .values(evento_id=evento_id, tipo=tipo, mp_payment_id=mp_payment_id, payload=payload)
        .on_conflict_do_nothing(index_elements=["proveedor", "evento_id"])
    )


def marcar_evento_procesado(db: Session, evento_id: str) -> None:
    db.execute(
        update(WebhookEvento)
        .where(WebhookEvento.proveedor == "mercadopago", WebhookEvento.evento_id == evento_id)
        .values(procesado_en=func.now())
    )


# --- Capturas del pago (cambio C-17) ------------------------------------------------------


def es_del_apoderado(db: Session, inscripcion_id: int, apoderado_id: int) -> bool:
    return (
        db.scalar(
            select(Inscripcion.id)
            .join(Alumno, Alumno.id == Inscripcion.alumno_id)
            .where(Inscripcion.id == inscripcion_id, Alumno.apoderado_id == apoderado_id)
        )
        is not None
    )


def contar_capturas(db: Session, inscripcion_id: int) -> int:
    return (
        db.scalar(
            select(func.count())
            .select_from(CapturaPago)
            .where(CapturaPago.inscripcion_id == inscripcion_id)
        )
        or 0
    )


def captura(db: Session, inscripcion_id: int, captura_id: int) -> CapturaPago | None:
    return db.scalars(
        select(CapturaPago)
        .options(undefer(CapturaPago.contenido))
        .where(CapturaPago.id == captura_id, CapturaPago.inscripcion_id == inscripcion_id)
    ).first()


def capturas_de(db: Session, inscripcion_ids: Sequence[int]) -> list[CapturaPago]:
    """Sin la imagen (columna diferida), de la más vieja a la más nueva."""
    if not inscripcion_ids:
        return []
    return list(
        db.scalars(
            select(CapturaPago)
            .where(CapturaPago.inscripcion_id.in_(inscripcion_ids))
            .order_by(CapturaPago.id)
        )
    )


def sha256_en_otras_inscripciones(db: Session, capturas: Sequence[CapturaPago]) -> set[str]:
    """Huellas de estas capturas que también aparecen en otra inscripción."""
    otras = aliased(CapturaPago)
    filas = db.execute(
        select(otras.sha256, otras.inscripcion_id).where(
            otras.sha256.in_({c.sha256 for c in capturas})
        )
    )
    inscripciones_por_huella: dict[str, set[int]] = {}
    for huella, inscripcion_id in filas:
        inscripciones_por_huella.setdefault(huella, set()).add(inscripcion_id)
    return {h for h, ids in inscripciones_por_huella.items() if len(ids) > 1}
