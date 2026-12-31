"""Panel admin mínimo (VG-11): inscritos, pago manual, anulación, horario, tarifas y franjas.

Reutiliza las consultas de ``repository`` y la respuesta de ``service``. Las operaciones
que ocupan o liberan cupo siguen el orden de bloqueo franja → horario → inscripción
(diseño de datos §4.4).
"""

import logging
import secrets
import uuid
from collections.abc import Mapping
from datetime import time, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import (
    CorreoYaRegistrado,
    CupoAgotado,
    EstadoNoPermite,
    HorarioInvalido,
    InscripcionesCerradas,
    MatriculaDuplicada,
    MontoNoCoincide,
    NivelSinHorario,
    NoEncontrado,
    OperacionDuplicada,
    PlanSinPrecio,
    TarifaInvalida,
    UniformeSinPrecio,
)
from app.modules.auth import repository as auth_repository
from app.modules.auth import seguridad
from app.modules.auth import service as auth_service
from app.modules.auth.schemas import RegistroEntrada
from app.modules.inscripciones import captura_service, repository
from app.modules.inscripciones import service as inscripciones_service
from app.modules.inscripciones.comprobante import TEXTO_MEDIO, TEXTO_PLAN, formato_soles
from app.modules.inscripciones.models import (
    Alumno,
    Categoria,
    Franja,
    Horario,
    Inscripcion,
    Nivel,
    Pago,
    Sede,
    Tarifa,
)
from app.modules.inscripciones.models.enums import Concepto, EstadoInscripcion, EstadoPago
from app.modules.inscripciones.reporte_admin import (
    ZONA_LIMA,
    DatosReporte,
    FilaReporte,
    generar_reporte_excel,
    generar_reporte_pdf,
)
from app.modules.inscripciones.schemas import (
    AnulacionEntrada,
    ApoderadoAdmin,
    CanchaAdmin,
    CapturasPendientes,
    CategoriaEntrada,
    CategoriaOferta,
    CompletarInscripcionAdmin,
    DiasNivel,
    FranjaAdminRespuesta,
    FranjaEntrada,
    HorarioAdmin,
    HorarioCanchasEntrada,
    HorarioEntrada,
    InscripcionAdmin,
    InscripcionAdminEntrada,
    NuevaFranja,
    NuevaInscripcion,
    PaginaInscripciones,
    PagoAdmin,
    PagoManualEntrada,
    RetiroHistorialEntrada,
    TarifaAdmin,
    TarifaEntrada,
)
from app.modules.inscripciones.service import (
    bloquear,
    estado_efectivo,
    franja_tiene_cupo,
    hhmm,
    hoy_en_lima,
    respuesta_de,
    tiene_otra_inscripcion_activa,
)

logger = logging.getLogger(__name__)


def crear_inscripcion_admin(
    db: Session, admin_id: int, datos: InscripcionAdminEntrada
) -> InscripcionAdmin:
    """Crea cuenta, reserva y registra el pago dentro de la transacción del request."""
    if datos.incompleta:
        return crear_inscripcion_incompleta(db, admin_id, datos)
    assert datos.apoderado is not None
    apoderado = auth_service.registrar(db, datos.apoderado)
    inscripcion_id = inscripciones_service.crear_inscripcion(
        db,
        apoderado.id,
        NuevaInscripcion(
            alumno=datos.inscripcion.alumno.model_dump(),
            franja_id=datos.inscripcion.franja_id,
            nivel_id=datos.inscripcion.nivel_id,
            plan=datos.inscripcion.plan,
            talla_uniforme=datos.inscripcion.talla_uniforme,
            consentimiento=datos.inscripcion.consentimiento,
        ),
    )
    if datos.resultado == "pagada":
        assert datos.pago is not None
        return registrar_pago_manual(db, admin_id, inscripcion_id, datos.pago)
    assert datos.motivo_anulacion is not None
    return anular(db, inscripcion_id, AnulacionEntrada(motivo=datos.motivo_anulacion))


def crear_inscripcion_incompleta(
    db: Session, admin_id: int, datos: InscripcionAdminEntrada
) -> InscripcionAdmin:
    """Crea un registro especial pagado con datos personales pendientes."""
    apoderado = datos.apoderado
    if apoderado is None:
        apoderado = RegistroEntrada(
            nombres="Pendiente",
            apellidos="Pendiente",
            correo=f"registro-incompleto-{uuid.uuid4()}@talentosaqp.pe",
            telefono="+51900000000",
            contrasena=secrets.token_urlsafe(32),
        )
    usuario = auth_service.registrar(db, apoderado)

    entrada = datos.inscripcion.alumno
    alumno = repository.alumno_por_dni(db, entrada.dni) if entrada.dni else None
    if alumno is None:
        alumno = Alumno(
            apoderado_id=usuario.id,
            nombres=entrada.nombres,
            apellidos=entrada.apellidos,
            dni=entrada.dni,
            fecha_nacimiento=entrada.fecha_nacimiento,
            sexo=entrada.sexo,
        )
        db.add(alumno)
        db.flush()
    else:
        alumno.nombres = entrada.nombres or alumno.nombres
        alumno.apellidos = entrada.apellidos or alumno.apellidos
        alumno.fecha_nacimiento = entrada.fecha_nacimiento or alumno.fecha_nacimiento
        alumno.sexo = entrada.sexo or alumno.sexo

    periodo = repository.periodo_vigente(db)
    if periodo is None or not periodo.inscripciones_abiertas:
        raise InscripcionesCerradas()
    franja = repository.franja_ofertada(db, datos.inscripcion.franja_id)
    if franja is None:
        raise NoEncontrado("La franja no existe.")
    nivel = db.get(Nivel, datos.inscripcion.nivel_id)
    if nivel is None:
        raise NoEncontrado("El nivel no existe.")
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

    tarifas = repository.tarifas_vigentes(db, hoy_en_lima())
    monto_matricula = tarifas.get(Concepto.MATRICULA)
    monto_plan = tarifas.get(datos.inscripcion.plan)
    if monto_matricula is None or monto_plan is None:
        raise PlanSinPrecio()
    monto_uniforme = tarifas.get(Concepto.UNIFORME) if datos.inscripcion.talla_uniforme else 0
    if monto_uniforme is None:
        raise UniformeSinPrecio()

    repository.bloquear_franja(db, franja.id)
    repository.bloquear_horario(db, horario.id)
    capacidad = repository.capacidad_por_franja(db, [franja.id]).get(franja.id, 0)
    ocupacion = repository.ocupacion_por_franja(db, periodo.id, [franja.id]).get(franja.id, 0)
    cap_horario = repository.capacidad_por_horario(db, [horario.id]).get(horario.id, 0)
    ocu_horario = repository.ocupacion_por_horario(db, periodo.id, [horario.id]).get(horario.id, 0)
    if ocupacion >= capacidad or ocu_horario >= cap_horario:
        raise CupoAgotado("Ya no hay cupos para ese nivel en la franja elegida.")

    ahora = repository.ahora(db)
    inscripcion = Inscripcion(
        alumno_id=alumno.id,
        periodo_id=periodo.id,
        franja_id=franja.id,
        horario_id=horario.id,
        nivel_id=nivel.id,
        consentimiento_id=None,
        plan=datos.inscripcion.plan,
        monto_matricula_centimos=monto_matricula,
        monto_plan_centimos=monto_plan,
        monto_uniforme_centimos=monto_uniforme,
        talla_uniforme=datos.inscripcion.talla_uniforme,
        fecha_inicio=inscripciones_service.fecha_de_inicio(
            periodo, ahora.astimezone(ZONA_LIMA).date()
        ),
        estado=EstadoInscripcion.PENDIENTE_PAGO,
        reserva_expira_en=inscripciones_service.limite_de_pago(ahora),
    )
    repository.agregar(db, inscripcion)
    db.flush()
    assert datos.pago is not None
    return registrar_pago_manual(db, admin_id, inscripcion.id, datos.pago)


def completar_inscripcion_admin(
    db: Session, inscripcion_id: int, datos: CompletarInscripcionAdmin
) -> InscripcionAdmin:
    """Completa datos personales de un registro especial y su cuenta asociada."""
    inscripcion = db.get(Inscripcion, inscripcion_id)
    if inscripcion is None:
        raise NoEncontrado("La inscripción no existe.")
    alumno = db.get(Alumno, inscripcion.alumno_id)
    if alumno is None:
        raise NoEncontrado("El alumno no existe.")

    for campo, valor in datos.alumno.model_dump(exclude_unset=True).items():
        setattr(alumno, campo, valor)

    if datos.apoderado is not None:
        apoderado = auth_repository.obtener_usuario(db, alumno.apoderado_id)
        if apoderado is None:
            raise NoEncontrado("El apoderado no existe.")
        cambios = datos.apoderado.model_dump(exclude_unset=True)
        correo = cambios.pop("correo", None)
        contrasena = cambios.pop("contrasena", None)
        for campo, valor in cambios.items():
            setattr(apoderado, campo, valor)
        if correo is not None:
            correo = auth_service.normalizar_email(correo)
            existente = auth_repository.obtener_usuario_por_email(db, correo)
            if existente is not None and existente.id != apoderado.id:
                raise CorreoYaRegistrado()
            apoderado.email = correo
        if contrasena is not None:
            apoderado.password_hash = seguridad.hashear_contrasena(contrasena)

    db.flush()
    return obtener(db, inscripcion_id)


# Estados que se pueden anular (diseño de datos §4.3). Las vencidas ya no ocupan cupo.
ANULABLES = (
    EstadoInscripcion.PENDIENTE_PAGO,
    EstadoInscripcion.PENDIENTE_EXAMEN,
    EstadoInscripcion.MATRICULADA,
    EstadoInscripcion.EN_REVISION,
)
# Mientras no exista la vista del entrenador (VG-26), el admin asigna el horario.
CON_HORARIO_ASIGNABLE = (
    EstadoInscripcion.PENDIENTE_EXAMEN,
    EstadoInscripcion.EN_REVISION,
    EstadoInscripcion.MATRICULADA,
)


# --- Listado y reportes -------------------------------------------------------------------


def _filtro(
    db: Session,
    sede_id: int | None,
    franja_id: int | None,
    estado: EstadoInscripcion | None,
    inscripcion_id: int | None = None,
    con_captura: bool = False,
    incluir_anuladas: bool = True,
    nivel_id: int | None = None,
    clasificacion_pago: str | None = None,
) -> repository.FiltroInscripciones | None:
    """Inscripciones del periodo vigente. None si todavía no hay periodo."""
    periodo = repository.periodo_vigente(db)
    if periodo is None:
        return None
    return repository.FiltroInscripciones(
        periodo_id=periodo.id if inscripcion_id is None else None,
        inscripcion_id=inscripcion_id,
        sede_id=sede_id,
        franja_id=franja_id,
        nivel_id=nivel_id,
        clasificacion_pago=clasificacion_pago,
        estado=estado,
        con_captura=con_captura,
        incluir_anuladas=incluir_anuladas,
    )


def _pago(pago: Pago | None) -> PagoAdmin | None:
    if pago is None:
        return None
    return PagoAdmin.model_validate(pago, from_attributes=True)


def _admin(db: Session, detalles: list[repository.DetalleInscripcion]) -> list[InscripcionAdmin]:
    ahora = repository.ahora(db)
    ids = [d.inscripcion.id for d in detalles]
    pagos = repository.pagos_por_inscripcion(db, ids)
    por_revisar = repository.pagos_por_revisar(db, ids)
    capturas = captura_service.resumenes(db, ids, marcar_repetidas=True)
    return [
        InscripcionAdmin(
            **respuesta_de(d, ahora, capturas.get(d.inscripcion.id, ())).model_dump(),
            franja_id=d.inscripcion.franja_id,
            horario_id=d.inscripcion.horario_id,
            apoderado=ApoderadoAdmin(
                nombres=d.apoderado.nombres,
                apellidos=d.apoderado.apellidos,
                correo=d.apoderado.email,
                telefono=d.apoderado.telefono,
            ),
            pago=_pago(pagos.get(d.inscripcion.id)),
            pagos_por_devolver=[
                PagoAdmin.model_validate(p, from_attributes=True)
                for p in por_revisar.get(d.inscripcion.id, [])
            ],
        )
        for d in detalles
    ]


def listar(
    db: Session,
    sede_id: int | None,
    franja_id: int | None,
    estado: EstadoInscripcion | None,
    pagina: int,
    por_pagina: int,
    con_captura: bool = False,
    incluir_anuladas: bool = False,
    nivel_id: int | None = None,
    clasificacion_pago: str | None = None,
) -> PaginaInscripciones:
    filtro = _filtro(
        db,
        sede_id,
        franja_id,
        estado,
        con_captura=con_captura,
        incluir_anuladas=incluir_anuladas,
        nivel_id=nivel_id,
        clasificacion_pago=clasificacion_pago,
    )
    if filtro is None:
        return PaginaInscripciones(items=[], total=0, pagina=pagina, por_pagina=por_pagina)
    detalles = repository.buscar_inscripciones(
        db, filtro, limite=por_pagina, desplazamiento=(pagina - 1) * por_pagina
    )
    return PaginaInscripciones(
        items=_admin(db, detalles),
        total=repository.contar_inscripciones(db, filtro),
        pagina=pagina,
        por_pagina=por_pagina,
    )


def capturas_pendientes(db: Session) -> CapturasPendientes:
    """Cuántas inscripciones del periodo tienen captura y aún no tienen pago (VG-35)."""
    filtro = _filtro(db, None, None, None, con_captura=True)
    total = 0 if filtro is None else repository.contar_inscripciones(db, filtro)
    return CapturasPendientes(total=total)


def obtener(db: Session, inscripcion_id: int) -> InscripcionAdmin:
    filtro = repository.FiltroInscripciones(inscripcion_id=inscripcion_id)
    detalles = repository.buscar_inscripciones(db, filtro)
    if not detalles:
        raise NoEncontrado("La inscripción no existe.")
    return _admin(db, detalles)[0]


# Textos de los reportes: no se exponen los códigos internos.
_ESTADOS_REPORTE = {
    EstadoInscripcion.PENDIENTE_PAGO: "Falta pagar",
    EstadoInscripcion.PENDIENTE_EXAMEN: "Pagado, falta examen",
    EstadoInscripcion.MATRICULADA: "Matriculado",
    EstadoInscripcion.VENCIDA: "Reserva vencida",
    EstadoInscripcion.EN_REVISION: "En revisión",
    EstadoInscripcion.ANULADA: "Anulada",
}
_ESTADOS_PAGO_REPORTE = {
    EstadoPago.PENDIENTE: "Pendiente",
    EstadoPago.APROBADO: "Aprobado",
    EstadoPago.RECHAZADO: "Rechazado",
    EstadoPago.POR_DEVOLVER: "Por revisar",
    EstadoPago.DEVUELTO: "Devuelto",
}


def _texto_reporte(textos: Mapping[Any, str], valor: str | None) -> str | None:
    return None if valor is None else textos.get(valor, valor)


def _datos_reporte(
    db: Session,
    admin_id: int,
    sede_id: int | None,
    franja_id: int | None,
    estado: EstadoInscripcion | None,
    con_captura: bool,
    incluir_anuladas: bool,
    incluir_dni: bool,
    nivel_id: int | None = None,
    clasificacion_pago: str | None = None,
) -> DatosReporte:
    """Datos comunes del Excel y PDF: filtros idénticos y DNI solo si se solicita."""
    filtro = _filtro(
        db,
        sede_id,
        franja_id,
        estado,
        con_captura=con_captura,
        incluir_anuladas=incluir_anuladas,
        nivel_id=nivel_id,
        clasificacion_pago=clasificacion_pago,
    )
    detalles = repository.buscar_inscripciones(db, filtro) if filtro else []
    inscripciones = _admin(db, detalles)
    dnis = {d.inscripcion.id: d.alumno.dni for d in detalles}
    logger.info(
        "Exportación de inscripciones: admin=%s incluir_dni=%s filas=%s",
        admin_id,
        incluir_dni,
        len(inscripciones),
    )
    reporte = []
    for item in inscripciones:
        pension = _texto_reporte(TEXTO_PLAN, item.plan) or ""
        conceptos = ["Matrícula", f"Pensión {pension.lower()}"]
        if item.monto_uniforme_centimos:
            conceptos.append("Uniforme")
        reporte.append(
            FilaReporte(
                codigo=item.codigo,
                alumno=f"{item.alumno.nombres} {item.alumno.apellidos}",
                dni=dnis.get(item.id) if incluir_dni else None,
                apoderado=f"{item.apoderado.nombres} {item.apoderado.apellidos}",
                telefono=item.apoderado.telefono,
                correo=item.apoderado.correo,
                sede=item.sede,
                categoria=item.categoria,
                horario=f"{item.hora_inicio}–{item.hora_fin}",
                nivel=item.nivel,
                dias=item.dias,
                estado=_texto_reporte(_ESTADOS_REPORTE, item.estado) or "",
                conceptos=" + ".join(conceptos),
                plan=pension,
                uniforme=(
                    formato_soles(item.monto_uniforme_centimos)
                    if item.monto_uniforme_centimos
                    else None
                ),
                talla=item.talla_uniforme,
                total=formato_soles(item.monto_total_centimos),
                total_centimos=item.monto_total_centimos,
                medio_pago=_texto_reporte(TEXTO_MEDIO, item.pago.medio) if item.pago else None,
                estado_pago=(
                    _texto_reporte(_ESTADOS_PAGO_REPORTE, item.pago.estado) if item.pago else None
                ),
                numero_operacion=item.pago.numero_operacion if item.pago else None,
                fecha_operacion=(
                    item.pago.fecha_operacion.isoformat()
                    if item.pago and item.pago.fecha_operacion
                    else None
                ),
            )
        )
    periodo = repository.periodo_vigente(db)
    return DatosReporte(
        filas=reporte,
        incluir_dni=incluir_dni,
        periodo=periodo.nombre if periodo else "",
        fecha_emision=repository.ahora(db).astimezone(ZONA_LIMA),
    )


def exportar_excel(
    db: Session,
    admin_id: int,
    sede_id: int | None,
    franja_id: int | None,
    estado: EstadoInscripcion | None,
    con_captura: bool,
    incluir_anuladas: bool,
    incluir_dni: bool,
    nivel_id: int | None = None,
    clasificacion_pago: str | None = None,
) -> bytes:
    """Libro XLSX filtrado, con resumen por estado y DNI opcional (RF-16)."""
    return generar_reporte_excel(
        _datos_reporte(
            db,
            admin_id,
            sede_id,
            franja_id,
            estado,
            con_captura,
            incluir_anuladas,
            incluir_dni,
            nivel_id,
            clasificacion_pago,
        )
    )


def exportar_pdf(
    db: Session,
    admin_id: int,
    sede_id: int | None,
    franja_id: int | None,
    estado: EstadoInscripcion | None,
    con_captura: bool,
    incluir_anuladas: bool,
    incluir_dni: bool,
    nivel_id: int | None = None,
    clasificacion_pago: str | None = None,
) -> bytes:
    """PDF A4 horizontal con el mismo listado y filtros del Excel (RF-16)."""
    return generar_reporte_pdf(
        _datos_reporte(
            db,
            admin_id,
            sede_id,
            franja_id,
            estado,
            con_captura,
            incluir_anuladas,
            incluir_dni,
            nivel_id,
            clasificacion_pago,
        )
    )


# --- Acciones sobre una inscripción ---------------------------------------------------------


def registrar_pago_manual(
    db: Session, admin_id: int, inscripcion_id: int, datos: PagoManualEntrada
) -> InscripcionAdmin:
    """Registra efectivo, Yape o transferencia y pasa a ``pendiente_examen``."""
    inscripcion = bloquear(db, inscripcion_id)
    estado = estado_efectivo(db, inscripcion)
    if estado not in (EstadoInscripcion.PENDIENTE_PAGO, EstadoInscripcion.VENCIDA):
        raise EstadoNoPermite("La inscripción ya tiene un pago aprobado o está anulada.")

    esperado = inscripcion.monto_total_centimos
    if datos.monto_centimos != esperado:
        raise MontoNoCoincide(
            f"El monto recibido ({formato_soles(datos.monto_centimos)}) no coincide con el"
            f" total de la inscripción ({formato_soles(esperado)})."
        )
    if datos.numero_operacion is not None and repository.existe_operacion(
        db, datos.medio, datos.numero_operacion
    ):
        raise OperacionDuplicada()

    if estado is EstadoInscripcion.VENCIDA:
        # Pago tardío (§4.3): solo si sigue habiendo cupo y el alumno no se volvió a inscribir.
        # ⚠️ Sin cupo, el pago no se registra: qué hacer con ese dinero está pendiente con
        # el cliente (VG-12), porque la academia no hace devoluciones.
        if tiene_otra_inscripcion_activa(db, inscripcion):
            raise MatriculaDuplicada(
                "La reserva venció y el alumno ya tiene otra inscripción activa en el periodo."
            )
        if not franja_tiene_cupo(db, inscripcion):
            raise CupoAgotado(
                "La reserva venció y la franja ya no tiene cupos. El pago no se registró."
            )

    pago = Pago(
        inscripcion_id=inscripcion.id,
        medio=datos.medio,
        monto_centimos=esperado,
        monto_confirmado_centimos=datos.monto_centimos,
        estado=EstadoPago.APROBADO,
        numero_operacion=datos.numero_operacion,
        fecha_operacion=datos.fecha_operacion,
        registrado_por=admin_id,
        aprobado_en=repository.ahora(db),
    )
    try:
        repository.agregar_pago(db, pago)
    except IntegrityError as error:
        restriccion = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
        if restriccion == "ux_pagos_operacion":
            raise OperacionDuplicada() from error
        if restriccion == "ux_pagos_aprobado":
            raise EstadoNoPermite("La inscripción ya tiene un pago aprobado.") from error
        raise

    inscripcion.estado = EstadoInscripcion.PENDIENTE_EXAMEN
    inscripcion.codigo_carnet = secrets.token_urlsafe(16)  # 128 bits, para el carnet (VG-19)
    db.flush()
    return obtener(db, inscripcion.id)


def anular(db: Session, inscripcion_id: int, datos: AnulacionEntrada) -> InscripcionAdmin:
    """Anula con motivo. Una anulada no cuenta en la ocupación (§4.5): el cupo se libera.

    El pago aprobado, si lo hay, no cambia: la academia no hace devoluciones (VG-28).
    """
    inscripcion = bloquear(db, inscripcion_id)
    if estado_efectivo(db, inscripcion) not in ANULABLES:
        raise EstadoNoPermite("La inscripción ya está vencida o anulada.")
    inscripcion.estado = EstadoInscripcion.ANULADA
    inscripcion.motivo_anulacion = datos.motivo
    db.flush()
    return obtener(db, inscripcion.id)


def archivar(
    db: Session, admin_id: int, inscripcion_id: int, datos: RetiroHistorialEntrada
) -> InscripcionAdmin:
    """Retira una reserva impaga del listado normal conservando su registro de auditoría."""
    inscripcion = inscripciones_service.bloquear(db, inscripcion_id)
    estado = estado_efectivo(db, inscripcion)
    if datos.motivo == "reserva_vencida" and estado is not EstadoInscripcion.VENCIDA:
        raise EstadoNoPermite("Solo se pueden retirar reservas vencidas por ese motivo.")
    if datos.motivo == "matricula_duplicada" and estado is not EstadoInscripcion.PENDIENTE_PAGO:
        raise EstadoNoPermite("Solo se pueden retirar reservas pendientes o vencidas.")
    if repository.tiene_pagos_o_capturas(db, inscripcion_id):
        raise EstadoNoPermite("No se puede retirar una inscripción con pagos o capturas asociados.")
    inscripcion.estado = EstadoInscripcion.ANULADA
    inscripcion.motivo_anulacion = (
        "Reserva vencida retirada del historial"
        if datos.motivo == "reserva_vencida"
        else "Matrícula duplicada retirada del historial"
    )
    logger.info(
        "Inscripción retirada del historial: admin=%s inscripcion=%s", admin_id, inscripcion_id
    )
    db.flush()
    return obtener(db, inscripcion_id)


def asignar_horario(db: Session, inscripcion_id: int, datos: HorarioEntrada) -> InscripcionAdmin:
    """Actualiza sede, franja, horario y nivel, y deja la inscripción ``matriculada``."""
    actual = db.get(Inscripcion, inscripcion_id)
    if actual is None:
        raise NoEncontrado("La inscripción no existe.")
    destino_id = db.scalar(select(Horario.franja_id).where(Horario.id == datos.horario_id))
    if destino_id is None:
        raise HorarioInvalido("El horario no existe.")
    origen_id = actual.franja_id
    # Orden estable incluso si dos traslados intercambian franjas.
    for franja_id in sorted({origen_id, destino_id}):
        repository.bloquear_franja(db, franja_id)
    destino = db.get_one(Franja, destino_id)
    if destino.categoria_id != db.get_one(Franja, origen_id).categoria_id:
        raise HorarioInvalido("Elige un horario de la categoría del alumno.")
    if not destino.activa or not db.get_one(Sede, destino.sede_id).activa:
        raise HorarioInvalido("La sede o la franja está inactiva.")
    horario = repository.bloquear_horario(db, datos.horario_id)
    if horario is None or horario.franja_id != destino_id or not horario.activo:
        raise HorarioInvalido("El horario ya no está disponible.")
    nivel = db.get(Nivel, datos.nivel_id)
    if nivel is None or nivel.grupo_dias_id != horario.grupo_dias_id:
        raise HorarioInvalido("Los días del horario no son los del nivel elegido.")
    inscripcion = repository.bloquear_inscripcion(db, inscripcion_id)
    assert inscripcion is not None
    db.refresh(inscripcion)
    if EstadoInscripcion(inscripcion.estado) not in CON_HORARIO_ASIGNABLE:
        raise EstadoNoPermite("Solo se asigna horario a una inscripción pagada.")

    if inscripcion.franja_id != origen_id:
        raise EstadoNoPermite("La matrícula cambió. Actualiza la página e inténtalo de nuevo.")
    if destino_id != origen_id:
        cupos = repository.capacidad_por_franja(db, [destino_id])
        usados = repository.ocupacion_por_franja(db, inscripcion.periodo_id, [destino_id])
        if usados.get(destino_id, 0) >= cupos.get(destino_id, 0):
            raise CupoAgotado("La franja elegida ya no tiene cupos.")
    if inscripcion.horario_id != horario.id:
        capacidad = repository.capacidad_de_horario(db, horario.id)
        ocupacion = repository.ocupacion_de_horario(
            db, inscripcion.periodo_id, horario.id, excluir_inscripcion_id=inscripcion.id
        )
        if ocupacion >= capacidad:
            raise CupoAgotado("El horario ya no tiene cupos.")

    inscripcion.franja_id = destino_id
    inscripcion.horario_id = horario.id
    inscripcion.nivel_id = nivel.id
    inscripcion.estado = EstadoInscripcion.MATRICULADA
    db.flush()
    return obtener(db, inscripcion.id)


# --- Tarifas y franjas --------------------------------------------------------------------


def listar_tarifas(db: Session) -> list[TarifaAdmin]:
    return [TarifaAdmin.model_validate(t, from_attributes=True) for t in repository.tarifas(db)]


def fijar_tarifa(db: Session, datos: TarifaEntrada) -> list[TarifaAdmin]:
    """Nuevo precio desde una fecha: la tarifa abierta se cierra el día anterior.

    Las inscripciones guardan la foto del precio, así que un cambio no afecta lo ya
    reservado. Si ya empieza ese mismo día, solo se corrige el monto.
    """
    if datos.vigente_desde < hoy_en_lima():
        raise TarifaInvalida("El precio nuevo no puede empezar en una fecha pasada.")
    abierta = repository.tarifa_abierta(db, datos.concepto)
    if abierta is not None and abierta.vigente_desde == datos.vigente_desde:
        abierta.monto_centimos = datos.monto_centimos
    elif abierta is not None and abierta.vigente_desde > datos.vigente_desde:
        raise TarifaInvalida(
            f"Ya hay un precio programado desde el {abierta.vigente_desde:%d/%m/%Y}."
            " Usa esa fecha para cambiarlo."
        )
    else:
        if abierta is not None:
            abierta.vigente_hasta = datos.vigente_desde - timedelta(days=1)
        repository.agregar_tarifa(
            db,
            Tarifa(
                concepto=datos.concepto,
                monto_centimos=datos.monto_centimos,
                vigente_desde=datos.vigente_desde,
            ),
        )
    try:
        db.flush()
    except IntegrityError as error:  # ex_tarifas_vigencia: superposición de vigencias
        raise TarifaInvalida("Ese precio se superpone con otro del mismo concepto.") from error
    return listar_tarifas(db)


def listar_franjas(db: Session) -> list[FranjaAdminRespuesta]:
    franjas = repository.franjas_admin(db)
    filas = repository.horarios_de_franjas(db, [f.franja.id for f in franjas])
    ids = [h.id for h, _ in filas]
    canchas = repository.canchas_por_horario(db, ids)
    capacidad = repository.capacidad_por_horario(db, ids)
    periodo = repository.periodo_vigente(db)
    ocupados = repository.ocupacion_por_horario(db, periodo.id, ids) if periodo else {}
    horarios: dict[int, list[HorarioAdmin]] = {}
    for horario, grupo in filas:
        horarios.setdefault(horario.franja_id, []).append(
            HorarioAdmin(
                id=horario.id,
                dias=DiasNivel(codigo=grupo.codigo, nombre=grupo.nombre),
                activo=horario.activo,
                canchas=canchas.get(horario.id, []),
                cupos=capacidad.get(horario.id, 0),
                ocupados=ocupados.get(horario.id, 0),
            )
        )
    return [
        FranjaAdminRespuesta(
            id=f.franja.id,
            sede_id=f.franja.sede_id,
            sede=f.sede,
            categoria_id=f.franja.categoria_id,
            categoria=f.categoria,
            hora_inicio=hhmm(f.franja.hora_inicio),
            hora_fin=hhmm(f.franja.hora_fin),
            activa=f.franja.activa,
            horarios=horarios.get(f.franja.id, []),
        )
        for f in franjas
    ]


def _franja_de(db: Session, franja_id: int) -> FranjaAdminRespuesta:
    return next(f for f in listar_franjas(db) if f.id == franja_id)


def _horas(inicio: str, fin: str) -> tuple[time, time]:
    hora_inicio, hora_fin = time.fromisoformat(inicio), time.fromisoformat(fin)
    if hora_fin <= hora_inicio:
        raise HorarioInvalido("La hora de fin debe ser posterior a la de inicio.")
    return hora_inicio, hora_fin


def _flush_franja(db: Session) -> None:
    try:
        db.flush()
    except IntegrityError as error:
        raise HorarioInvalido(
            "Ya hay una franja de esa categoría a esa hora en la sede."
        ) from error


def _sin_choque_de_canchas(db: Session, franja_id: int) -> None:
    """Una cancha no puede estar en dos franjas a la vez (mismos días y horas que se cruzan).

    Se llama con el cambio ya enviado (``flush``): si choca, se lanza el error y la
    transacción se deshace entera. Una franja inactiva no se valida ni bloquea a otras.
    """
    choque = repository.choque_de_cancha(db, franja_id)
    if choque is not None:
        raise HorarioInvalido(
            f"La {choque.cancha} ya está asignada los {choque.dias.lower()} a la franja"
            f" {choque.categoria} ({hhmm(choque.hora_inicio)} a {hhmm(choque.hora_fin)}),"
            " que se cruza en horario. Elige otra cancha u otra hora."
        )


def _validar_canchas(db: Session, sede_id: int, cancha_ids: list[int]) -> list[int]:
    validas = {c.id for c in repository.canchas(db) if c.sede_id == sede_id and c.activa}
    elegidas = sorted(set(cancha_ids))
    if not set(elegidas) <= validas:
        raise HorarioInvalido("Las canchas deben ser de la sede de la franja y estar activas.")
    return elegidas


def cambiar_franja(db: Session, franja_id: int, datos: FranjaEntrada) -> FranjaAdminRespuesta:
    """Activa o desactiva una franja, o cambia sus horas.

    Desactivarla la saca de la oferta. Si cambian las horas, las inscripciones que ya tiene
    pasan al nuevo horario (el comprobante y los listados leen la franja).
    """
    # Orden de bloqueo: sede → franja (los cambios del panel; ver repository.bloquear_sede).
    sede_id = repository.sede_de_franja(db, franja_id)
    if sede_id is None:
        raise NoEncontrado("La franja no existe.")
    repository.bloquear_sede(db, sede_id)
    repository.bloquear_franja(db, franja_id)
    franja = db.get(Franja, franja_id)
    if franja is None:
        raise NoEncontrado("La franja no existe.")
    if datos.activa is not None:
        franja.activa = datos.activa
    if datos.hora_inicio is not None or datos.hora_fin is not None:
        franja.hora_inicio, franja.hora_fin = _horas(
            datos.hora_inicio or hhmm(franja.hora_inicio), datos.hora_fin or hhmm(franja.hora_fin)
        )
    _flush_franja(db)
    _sin_choque_de_canchas(db, franja_id)
    return _franja_de(db, franja_id)


def crear_franja(db: Session, datos: NuevaFranja) -> FranjaAdminRespuesta:
    """Franja nueva con un horario por grupo de días (L-M-V y M-J-S) en las canchas elegidas."""
    if db.get(Sede, datos.sede_id) is None:
        raise NoEncontrado("La sede no existe.")
    if db.get(Categoria, datos.categoria_id) is None:
        raise NoEncontrado("La categoría no existe.")
    repository.bloquear_sede(db, datos.sede_id)  # primero el candado de la sede
    canchas = _validar_canchas(db, datos.sede_id, datos.canchas)
    hora_inicio, hora_fin = _horas(datos.hora_inicio, datos.hora_fin)
    franja = Franja(
        sede_id=datos.sede_id,
        categoria_id=datos.categoria_id,
        hora_inicio=hora_inicio,
        hora_fin=hora_fin,
    )
    db.add(franja)
    _flush_franja(db)
    for grupo in repository.grupos_dias(db):
        horario = Horario(franja_id=franja.id, grupo_dias_id=grupo.id)
        db.add(horario)
        db.flush()
        repository.fijar_canchas(db, horario.id, canchas)
    _sin_choque_de_canchas(db, franja.id)
    return _franja_de(db, franja.id)


def cambiar_horario(
    db: Session, horario_id: int, datos: HorarioCanchasEntrada
) -> FranjaAdminRespuesta:
    """Cambia las canchas (y con ellas el cupo) o activa/desactiva un horario.

    No deja bajar el cupo por debajo de los alumnos que ya lo ocupan.
    """
    ubicacion = repository.franja_y_sede_de_horario(db, horario_id)
    if ubicacion is None:
        raise NoEncontrado("El horario no existe.")
    franja_id, sede_id = ubicacion
    # Orden de bloqueo: sede → franja → horario (§4.4 más el candado de la sede).
    repository.bloquear_sede(db, sede_id)
    repository.bloquear_franja(db, franja_id)
    horario = repository.bloquear_horario(db, horario_id)
    assert horario is not None
    franja = db.get_one(Franja, horario.franja_id)
    if datos.canchas is not None:
        canchas = _validar_canchas(db, franja.sede_id, datos.canchas)
        nuevo_cupo = sum(c.capacidad for c in repository.canchas(db) if c.id in canchas)
        periodo = repository.periodo_vigente(db)
        if periodo is not None:
            ocupados = repository.ocupacion_por_horario(db, periodo.id, [horario.id]).get(
                horario.id, 0
            )
            if nuevo_cupo < ocupados:
                raise HorarioInvalido(
                    f"Este horario ya tiene {ocupados} alumnos: no puede quedar con"
                    f" {nuevo_cupo} cupos."
                )
        repository.fijar_canchas(db, horario.id, canchas)
    if datos.activo is not None:
        horario.activo = datos.activo
    db.flush()
    _sin_choque_de_canchas(db, franja.id)
    return _franja_de(db, franja.id)


def listar_categorias(db: Session) -> list[CategoriaOferta]:
    return [
        CategoriaOferta.model_validate(c, from_attributes=True) for c in repository.categorias(db)
    ]


def _guardar_categoria(db: Session, categoria: Categoria, datos: CategoriaEntrada) -> None:
    if datos.edad_max < datos.edad_min:
        raise HorarioInvalido("La edad máxima no puede ser menor que la mínima.")
    categoria.nombre = datos.nombre
    categoria.edad_min = datos.edad_min
    categoria.edad_max = datos.edad_max
    categoria.sexo = datos.sexo.value if datos.sexo else None
    categoria.edad_min_femenino = datos.edad_min_femenino
    try:
        db.flush()
    except IntegrityError as error:
        raise HorarioInvalido("Ya hay una categoría con ese nombre.") from error


def cambiar_categoria(db: Session, categoria_id: int, datos: CategoriaEntrada) -> CategoriaOferta:
    """Cambia nombre, edades o sexo. Las inscripciones ya hechas no cambian: la edad solo
    se revisa al inscribir."""
    categoria = db.get(Categoria, categoria_id)
    if categoria is None:
        raise NoEncontrado("La categoría no existe.")
    _guardar_categoria(db, categoria, datos)
    return CategoriaOferta.model_validate(categoria, from_attributes=True)


def crear_categoria(db: Session, datos: CategoriaEntrada) -> CategoriaOferta:
    categoria = Categoria()
    db.add(categoria)
    _guardar_categoria(db, categoria, datos)
    return CategoriaOferta.model_validate(categoria, from_attributes=True)


def listar_canchas(db: Session) -> list[CanchaAdmin]:
    return [CanchaAdmin.model_validate(c, from_attributes=True) for c in repository.canchas(db)]
