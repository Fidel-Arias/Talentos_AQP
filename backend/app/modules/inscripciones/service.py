"""Reglas de la oferta y de la inscripción con reserva de cupo (VG-8).

Diseño de la solución §5 y §6.1; diseño de datos §4.4 (orden de bloqueo) y §4.5
(ocupación). Los errores son subclases de ``ErrorDominio``; el router no captura nada.
"""

from collections.abc import Sequence
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import (
    AlumnoYaRegistrado,
    CategoriaIncompatible,
    ConsentimientoDesactualizado,
    ConsentimientoNoCorresponde,
    CupoAgotado,
    InscripcionesCerradas,
    MatriculaDuplicada,
    NivelSinHorario,
    NoEncontrado,
    PlanSinPrecio,
    UniformeSinPrecio,
)
from app.modules.inscripciones import consentimiento, repository
from app.modules.inscripciones.models import (
    Alumno,
    CapturaPago,
    Categoria,
    Consentimiento,
    Franja,
    Inscripcion,
    Nivel,
    Periodo,
)
from app.modules.inscripciones.models.enums import (
    Concepto,
    EstadoInscripcion,
    Parentesco,
    Sexo,
)
from app.modules.inscripciones.schemas import (
    AlumnoInscripcion,
    CapturaResumen,
    CategoriaOferta,
    DiasNivel,
    FranjaOferta,
    HorarioOferta,
    InscripcionRespuesta,
    NivelOferta,
    NuevaInscripcion,
    Oferta,
    PeriodoOferta,
    SedeOferta,
    Sugerencias,
    TarifasOferta,
    Turno,
)

ZONA_LIMA = ZoneInfo("America/Lima")
MEDIODIA = time(12, 0)
# Desde esta hora la franja es del turno noche (Don Bosco).
INICIO_NOCHE = time(18, 0)
# Desde esta edad (a la fecha de corte) el alumno se inscribe él mismo y acepta su propio
# consentimiento (parentesco "titular"); antes, lo inscribe su madre, padre o tutor.
MAYORIA_DE_EDAD = 18
DOMINGO = 7  # isoweekday: las clases son de lunes a sábado (LMV y MJS)


def hoy_en_lima() -> date:
    return datetime.now(ZONA_LIMA).date()


def hhmm(valor: time) -> str:
    return valor.strftime("%H:%M")


def edad_a_fecha(fecha_nacimiento: date, fecha_corte: date) -> int:
    """Años cumplidos a la fecha de corte del periodo."""
    cumplio = (fecha_corte.month, fecha_corte.day) >= (fecha_nacimiento.month, fecha_nacimiento.day)
    return fecha_corte.year - fecha_nacimiento.year - (0 if cumplio else 1)


def admite(categoria: Categoria, edad: int, sexo: Sexo) -> bool:
    """Única regla de edad y sexo: la usan la oferta, las sugerencias y la inscripción."""
    if not (categoria.edad_min <= edad <= categoria.edad_max and categoria.sexo in (None, sexo)):
        return False
    minima_mujeres = categoria.edad_min_femenino
    return sexo != Sexo.FEMENINO or minima_mujeres is None or edad >= minima_mujeres


def fecha_de_inicio(periodo: Periodo, hoy: date) -> date:
    """Primer día que se presenta (RF-12); para un alumno nuevo, el día del examen.

    El inicio de clases del periodo o, si ya empezaron, el siguiente día de clase.
    """
    if hoy < periodo.fecha_inicio_clases:
        return periodo.fecha_inicio_clases
    dia = hoy + timedelta(days=1)
    while dia.isoweekday() == DOMINGO:
        dia += timedelta(days=1)
    return dia


def _periodo(db: Session) -> Periodo:
    periodo = repository.periodo_vigente(db)
    if periodo is None:
        raise NoEncontrado("Todavía no hay un periodo de inscripciones.")
    return periodo


def _tarifas(db: Session) -> TarifasOferta:
    vigentes = repository.tarifas_vigentes(db, hoy_en_lima())
    if Concepto.MATRICULA not in vigentes or Concepto.MENSUAL not in vigentes:
        raise NoEncontrado("La academia aún no publicó sus precios.")
    return TarifasOferta(
        matricula=vigentes[Concepto.MATRICULA],
        mensual=vigentes[Concepto.MENSUAL],
        semestral=vigentes.get(Concepto.SEMESTRAL),
        anual=vigentes.get(Concepto.ANUAL),
        uniforme=vigentes.get(Concepto.UNIFORME),
    )


def _categoria(categoria: Categoria) -> CategoriaOferta:
    return CategoriaOferta(
        id=categoria.id,
        nombre=categoria.nombre,
        edad_min=categoria.edad_min,
        edad_max=categoria.edad_max,
        sexo=Sexo(categoria.sexo) if categoria.sexo else None,
        edad_min_femenino=categoria.edad_min_femenino,
    )


def turno_de(hora_inicio: time) -> Turno:
    if hora_inicio < MEDIODIA:
        return "manana"
    return "tarde" if hora_inicio < INICIO_NOCHE else "noche"


def _franjas_con_cupos(
    db: Session, periodo: Periodo, franjas: Sequence[Franja]
) -> list[FranjaOferta]:
    """Cupos por franja y por grupo de días (horario).

    Las inscripciones hechas antes de elegir nivel ocupan la franja sin horario (§4.5): como
    no se sabe en qué días entrenarán, se restan de todos sus grupos de días.
    """
    ids = [f.id for f in franjas]
    capacidad = repository.capacidad_por_franja(db, ids)
    ocupacion = repository.ocupacion_por_franja(db, periodo.id, ids)
    horarios = repository.horarios_activos(db, ids)
    horario_ids = [h.id for h, _ in horarios]
    cap_horario = repository.capacidad_por_horario(db, horario_ids)
    ocu_horario = repository.ocupacion_por_horario(db, periodo.id, horario_ids)
    sin_horario = repository.sin_horario_por_franja(db, periodo.id, ids)

    resultado = []
    for f in franjas:
        libres = max(capacidad.get(f.id, 0) - ocupacion.get(f.id, 0), 0)
        resultado.append(
            FranjaOferta(
                id=f.id,
                sede_id=f.sede_id,
                categoria_id=f.categoria_id,
                hora_inicio=hhmm(f.hora_inicio),
                hora_fin=hhmm(f.hora_fin),
                turno=turno_de(f.hora_inicio),
                cupos_libres=libres,
                horarios=[
                    HorarioOferta(
                        id=h.id,
                        dias=DiasNivel(codigo=g.codigo, nombre=g.nombre),
                        cupos_libres=min(
                            max(
                                cap_horario.get(h.id, 0)
                                - ocu_horario.get(h.id, 0)
                                - sin_horario.get(f.id, 0),
                                0,
                            ),
                            libres,
                        ),
                    )
                    for h, g in horarios
                    if h.franja_id == f.id
                ],
            )
        )
    return resultado


# --- Oferta (público) ---------------------------------------------------------------------


def obtener_oferta(db: Session) -> Oferta:
    periodo = _periodo(db)
    return Oferta(
        periodo=PeriodoOferta.model_validate(periodo, from_attributes=True),
        tarifas=_tarifas(db),
        sedes=[
            SedeOferta(id=s.id, nombre=s.nombre, direccion=s.direccion)
            for s in repository.sedes_activas(db)
        ],
        categorias=[_categoria(c) for c in repository.categorias(db)],
        niveles=[
            NivelOferta(
                id=nivel.id,
                nombre=nivel.nombre,
                orden=nivel.orden,
                dias=DiasNivel(codigo=grupo.codigo, nombre=grupo.nombre),
            )
            for nivel, grupo in repository.niveles_con_dias(db)
        ],
        franjas=_franjas_con_cupos(db, periodo, repository.franjas_ofertadas(db)),
    )


def obtener_sugerencias(db: Session, fecha_nacimiento: date, sexo: Sexo) -> Sugerencias:
    periodo = _periodo(db)
    edad = edad_a_fecha(fecha_nacimiento, periodo.fecha_corte_edad)
    # Las categorías pueden superponerse en edad (mañana y tarde): se ofrecen todas.
    categorias = [c for c in repository.categorias(db) if admite(c, edad, sexo)]
    if not categorias:
        return Sugerencias(edad=edad, categorias=[], franjas=[])
    ofertadas = repository.franjas_ofertadas(db, [c.id for c in categorias])
    franjas = _franjas_con_cupos(db, periodo, ofertadas)
    return Sugerencias(
        edad=edad,
        categorias=[_categoria(c) for c in categorias],
        franjas=[f for f in franjas if f.cupos_libres > 0],
    )


# --- Inscripción --------------------------------------------------------------------------


def _alumno(db: Session, apoderado_id: int, datos: NuevaInscripcion) -> Alumno:
    """Crea el alumno o reutiliza el del mismo apoderado con ese DNI."""
    entrada = datos.alumno
    alumno = repository.alumno_por_dni(db, entrada.dni)
    if alumno is not None and alumno.apoderado_id != apoderado_id:
        # El mensaje no revela que el DNI existe; el propietario verifica y reasigna.
        raise AlumnoYaRegistrado()
    if alumno is None:
        alumno = Alumno(apoderado_id=apoderado_id, dni=entrada.dni)
    # Lo último que escribió el apoderado (rectificación de sus propios datos).
    alumno.nombres = entrada.nombres
    alumno.apellidos = entrada.apellidos
    alumno.fecha_nacimiento = entrada.fecha_nacimiento
    alumno.sexo = entrada.sexo
    _guardar(db, alumno)
    return alumno


def _guardar(db: Session, *objetos: Alumno | Consentimiento | Inscripcion) -> None:
    """``flush`` que traduce las restricciones únicas a errores de dominio (409, no 500)."""
    try:
        repository.agregar(db, *objetos)
    except IntegrityError as error:
        restriccion = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
        # ux_inscripcion_activa: dos peticiones del mismo alumno a la vez (§4.4, paso 3).
        # uq_alumnos_dni: doble envío del mismo alumno nuevo.
        if restriccion in ("ux_inscripcion_activa", "uq_alumnos_dni"):
            raise MatriculaDuplicada() from error
        raise


def limite_de_pago(ahora: datetime) -> datetime:
    """Hasta cuándo se puede pagar: el final de ese mismo día en Lima (C-19)."""
    return datetime.combine(ahora.astimezone(ZONA_LIMA).date(), time.max, ZONA_LIMA)


def crear_inscripcion(db: Session, apoderado_id: int, datos: NuevaInscripcion) -> int:
    """Reserva el cupo en la franja y deja la inscripción en ``pendiente_pago``."""
    periodo = repository.periodo_vigente(db)
    if periodo is None or not periodo.inscripciones_abiertas:
        raise InscripcionesCerradas()
    version = datos.consentimiento.version
    huella = consentimiento.huella(version)
    vigentes = (consentimiento.VERSION_VIGENTE, consentimiento.VERSION_ADULTO)
    if version not in vigentes or huella is None:
        raise ConsentimientoDesactualizado()

    # Antes de crear nada: un adulto acepta por sí mismo (titular, texto de adultos); un
    # menor, por su madre, padre o tutor (texto de representante).
    edad = edad_a_fecha(datos.alumno.fecha_nacimiento, periodo.fecha_corte_edad)
    adulto = edad >= MAYORIA_DE_EDAD
    es_titular = datos.consentimiento.parentesco == Parentesco.TITULAR
    version_esperada = consentimiento.VERSION_ADULTO if adulto else consentimiento.VERSION_VIGENTE
    if es_titular != adulto or version != version_esperada:
        raise ConsentimientoNoCorresponde()

    # Precio calculado por el servidor y guardado como foto (no cambia si cambia la tarifa).
    tarifas = repository.tarifas_vigentes(db, hoy_en_lima())
    monto_matricula = tarifas.get(Concepto.MATRICULA)
    monto_plan = tarifas.get(datos.plan)
    if monto_matricula is None or monto_plan is None:
        raise PlanSinPrecio()
    monto_uniforme = tarifas.get(Concepto.UNIFORME) if datos.talla_uniforme else 0
    if monto_uniforme is None:
        raise UniformeSinPrecio()

    franja = repository.franja_ofertada(db, datos.franja_id)
    if franja is None:
        raise NoEncontrado("La franja no existe.")
    nivel = db.get(Nivel, datos.nivel_id)
    if nivel is None:
        raise NoEncontrado("El nivel no existe.")
    # El nivel fija los días (E-01.2): el horario es el de la franja con esos días.
    horario = next(
        (
            h
            for h, _ in repository.horarios_activos(db, [franja.id])
            if h.grupo_dias_id == nivel.grupo_dias_id
        ),
        None,
    )
    if horario is None:
        raise NivelSinHorario()
    categoria = db.get_one(Categoria, franja.categoria_id)
    if not admite(categoria, edad, datos.alumno.sexo):
        raise CategoriaIncompatible()

    alumno = _alumno(db, apoderado_id, datos)

    # Orden de bloqueo del §4.4: vencer sus reservas viejas, bloquear la franja, contar.
    repository.vencer_reservas_del_alumno(db, alumno.id, periodo.id)
    if repository.tiene_inscripcion_activa(db, alumno.id, periodo.id):
        raise MatriculaDuplicada()
    # Orden franja → horario (§4.4). Se cuida el cupo del horario (sus días) y el de la
    # franja (incluye inscripciones anteriores sin horario).
    repository.bloquear_franja(db, franja.id)
    repository.bloquear_horario(db, horario.id)
    capacidad = repository.capacidad_por_franja(db, [franja.id]).get(franja.id, 0)
    ocupacion = repository.ocupacion_por_franja(db, periodo.id, [franja.id]).get(franja.id, 0)
    cap_horario = repository.capacidad_por_horario(db, [horario.id]).get(horario.id, 0)
    ocu_horario = repository.ocupacion_por_horario(db, periodo.id, [horario.id]).get(horario.id, 0)
    # Las inscripciones sin días asignados cuentan en todos los grupos de días.
    ocu_horario += repository.sin_horario_por_franja(db, periodo.id, [franja.id]).get(franja.id, 0)
    if ocupacion >= capacidad or ocu_horario >= cap_horario:
        raise CupoAgotado("Ya no hay cupos para ese nivel en la franja elegida.")

    registro = Consentimiento(
        apoderado_id=apoderado_id,
        alumno_id=alumno.id,
        parentesco=datos.consentimiento.parentesco,
        declara_representacion=True,
        version=datos.consentimiento.version,
        texto_sha256=huella,
    )
    _guardar(db, registro)
    ahora = repository.ahora(db)
    inscripcion = Inscripcion(
        alumno_id=alumno.id,
        periodo_id=periodo.id,
        franja_id=franja.id,
        horario_id=horario.id,
        nivel_id=nivel.id,
        consentimiento_id=registro.id,
        plan=datos.plan,
        monto_matricula_centimos=monto_matricula,
        monto_plan_centimos=monto_plan,
        monto_uniforme_centimos=monto_uniforme,
        talla_uniforme=datos.talla_uniforme,
        fecha_inicio=fecha_de_inicio(periodo, ahora.astimezone(ZONA_LIMA).date()),
        estado=EstadoInscripcion.PENDIENTE_PAGO,
        reserva_expira_en=limite_de_pago(ahora),
    )
    _guardar(db, inscripcion)  # flush antes de responder: una violación es 409, no 201
    return inscripcion.id


# --- Bloqueo y estado efectivo (compartidos con el panel admin y los pagos) -----------------


def bloquear(db: Session, inscripcion_id: int) -> Inscripcion:
    """Bloquea la franja y luego la inscripción (orden del §4.4)."""
    actual = db.get(Inscripcion, inscripcion_id)
    if actual is None:
        raise NoEncontrado("La inscripción no existe.")
    repository.bloquear_franja(db, actual.franja_id)
    inscripcion = repository.bloquear_inscripcion(db, inscripcion_id)
    assert inscripcion is not None
    db.refresh(inscripcion)
    return inscripcion


def estado_efectivo(db: Session, inscripcion: Inscripcion) -> EstadoInscripcion:
    """El estado con la reserva vencida que la limpieza aún no marcó ya como ``vencida``."""
    estado = EstadoInscripcion(inscripcion.estado)
    if (
        estado is EstadoInscripcion.PENDIENTE_PAGO
        and inscripcion.reserva_expira_en <= repository.ahora(db)
    ):
        return EstadoInscripcion.VENCIDA
    return estado


def tiene_otra_inscripcion_activa(db: Session, inscripcion: Inscripcion) -> bool:
    """El alumno ya se volvió a inscribir en el periodo (pago tardío, §4.3)."""
    return repository.tiene_inscripcion_activa(
        db, inscripcion.alumno_id, inscripcion.periodo_id, excluir_id=inscripcion.id
    )


def franja_tiene_cupo(db: Session, inscripcion: Inscripcion) -> bool:
    """Hay cupo libre en la franja y, si ya tiene, en el horario (pago tardío, §4.3)."""
    franja = inscripcion.franja_id
    capacidad = repository.capacidad_por_franja(db, [franja]).get(franja, 0)
    ocupacion = repository.ocupacion_por_franja(db, inscripcion.periodo_id, [franja])
    if ocupacion.get(franja, 0) >= capacidad:
        return False
    horario = inscripcion.horario_id
    if horario is None:
        return True
    cap_horario = repository.capacidad_por_horario(db, [horario]).get(horario, 0)
    ocu_horario = repository.ocupacion_por_horario(db, inscripcion.periodo_id, [horario])
    sin_horario = repository.sin_horario_por_franja(db, inscripcion.periodo_id, [franja])
    return ocu_horario.get(horario, 0) + sin_horario.get(franja, 0) < cap_horario


# --- Mis inscripciones --------------------------------------------------------------------


def codigo_de(inscripcion_id: int) -> str:
    """Código corto para el mensaje del Yape directo y el comprobante: "INS-0123"."""
    return f"INS-{inscripcion_id:04d}"


def _enmascarar(dni: str | None) -> str:
    return f"{dni[0]}•••••{dni[-2:]}" if dni else ""


def respuesta_de(
    detalle: repository.DetalleInscripcion,
    ahora: datetime,
    capturas: Sequence[CapturaResumen] = (),
) -> InscripcionRespuesta:
    i = detalle.inscripcion
    estado = EstadoInscripcion(i.estado)
    # Una reserva vencida que la limpieza aún no marcó ya no ocupa cupo: se muestra vencida.
    if estado is EstadoInscripcion.PENDIENTE_PAGO and i.reserva_expira_en <= ahora:
        estado = EstadoInscripcion.VENCIDA
    return InscripcionRespuesta(
        id=i.id,
        codigo=codigo_de(i.id),
        periodo=detalle.periodo,
        alumno=AlumnoInscripcion(
            nombres=detalle.alumno.nombres or "",
            apellidos=detalle.alumno.apellidos or "",
            dni_enmascarado=_enmascarar(detalle.alumno.dni),
        ),
        sede=detalle.sede,
        categoria=detalle.categoria,
        hora_inicio=hhmm(detalle.hora_inicio),
        hora_fin=hhmm(detalle.hora_fin),
        plan=i.plan,
        estado=estado,
        nivel=detalle.nivel,
        dias=detalle.dias,
        monto_matricula_centimos=i.monto_matricula_centimos,
        monto_plan_centimos=i.monto_plan_centimos,
        monto_uniforme_centimos=i.monto_uniforme_centimos,
        talla_uniforme=i.talla_uniforme,
        monto_total_centimos=i.monto_total_centimos,
        fecha_inicio=i.fecha_inicio,
        reserva_expira_en=i.reserva_expira_en,
        motivo_anulacion=i.motivo_anulacion,
        capturas=list(capturas),
    )


def listar_inscripciones(db: Session, apoderado_id: int) -> list[InscripcionRespuesta]:
    ahora = repository.ahora(db)
    filtro = repository.FiltroInscripciones(apoderado_id=apoderado_id)
    detalles = repository.buscar_inscripciones(db, filtro)
    capturas = _capturas(db, [d.inscripcion.id for d in detalles])
    return [respuesta_de(d, ahora, capturas.get(d.inscripcion.id, ())) for d in detalles]


def _capturas(db: Session, ids: Sequence[int]) -> dict[int, list[CapturaResumen]]:
    return {
        i: [CapturaResumen(id=c.id, subida_en=c.subida_en) for c in lista]
        for i, lista in _agrupar(repository.capturas_de(db, ids)).items()
    }


def _agrupar(capturas: Sequence[CapturaPago]) -> dict[int, list[CapturaPago]]:
    grupos: dict[int, list[CapturaPago]] = {}
    for c in capturas:
        grupos.setdefault(c.inscripcion_id, []).append(c)
    return grupos


def obtener_inscripcion(
    db: Session, apoderado_id: int, inscripcion_id: int
) -> InscripcionRespuesta:
    """Una inscripción ajena responde igual que una inexistente (404): no se revela que existe."""
    filtro = repository.FiltroInscripciones(
        apoderado_id=apoderado_id, inscripcion_id=inscripcion_id
    )
    detalle = repository.buscar_inscripciones(db, filtro)
    if not detalle:
        raise NoEncontrado("La inscripción no existe.")
    capturas = _capturas(db, [inscripcion_id]).get(inscripcion_id, ())
    return respuesta_de(detalle[0], repository.ahora(db), capturas)
