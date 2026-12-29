"""Panel admin mínimo (VG-11): inscritos, pago manual, anulación, horario, tarifas y franjas.

Reutiliza las consultas de ``repository`` y la respuesta de ``service``. Las operaciones
que ocupan o liberan cupo siguen el orden de bloqueo franja → horario → inscripción
(diseño de datos §4.4).
"""

import csv
import io
import logging
import secrets
from collections.abc import Mapping
from datetime import time, timedelta
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import (
    CupoAgotado,
    EstadoNoPermite,
    HorarioInvalido,
    MatriculaDuplicada,
    MontoNoCoincide,
    NoEncontrado,
    OperacionDuplicada,
    TarifaInvalida,
)
from app.modules.auth import service as auth_service
from app.modules.inscripciones import captura_service, repository
from app.modules.inscripciones import service as inscripciones_service
from app.modules.inscripciones.comprobante import (
    TEXTO_MEDIO,
    TEXTO_PLAN,
    ZONA_LIMA,
    formato_soles,
)
from app.modules.inscripciones.models import (
    Categoria,
    Franja,
    Horario,
    Inscripcion,
    Nivel,
    Pago,
    Sede,
    Tarifa,
)
from app.modules.inscripciones.models.enums import EstadoInscripcion, EstadoPago
from app.modules.inscripciones.reporte_admin import DatosReporte, FilaReporte, generar_reporte_pdf
from app.modules.inscripciones.schemas import (
    AnulacionEntrada,
    ApoderadoAdmin,
    CanchaAdmin,
    CapturasPendientes,
    CategoriaEntrada,
    CategoriaOferta,
    DiasNivel,
    FranjaAdminRespuesta,
    FranjaEntrada,
    HorarioAdmin,
    HorarioCanchasEntrada,
    HorarioEntrada,
    InscripcionAdmin,
    InscripcionAdminEntrada,
    NuevaFranja,
    PaginaInscripciones,
    PagoAdmin,
    PagoManualEntrada,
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
    apoderado = auth_service.registrar(db, datos.apoderado)
    inscripcion_id = inscripciones_service.crear_inscripcion(db, apoderado.id, datos.inscripcion)
    if datos.resultado == "pagada":
        assert datos.pago is not None
        return registrar_pago_manual(db, admin_id, inscripcion_id, datos.pago)
    assert datos.motivo_anulacion is not None
    return anular(db, inscripcion_id, AnulacionEntrada(motivo=datos.motivo_anulacion))


# Estados que se pueden anular (diseño de datos §4.3). Las vencidas ya no ocupan cupo.
ANULABLES = (
    EstadoInscripcion.PENDIENTE_PAGO,
    EstadoInscripcion.MATRICULADA,
    EstadoInscripcion.EN_REVISION,
)
# Mientras no exista la vista del entrenador (VG-26), el admin asigna el horario.
CON_HORARIO_ASIGNABLE = (
    EstadoInscripcion.EN_REVISION,
    EstadoInscripcion.MATRICULADA,
)


# --- Listado y CSV ------------------------------------------------------------------------


def _filtro(
    db: Session,
    sede_id: int | None,
    franja_id: int | None,
    estado: EstadoInscripcion | None,
    inscripcion_id: int | None = None,
    con_captura: bool = False,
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
        estado=estado,
        con_captura=con_captura,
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
) -> PaginaInscripciones:
    filtro = _filtro(db, sede_id, franja_id, estado, con_captura=con_captura)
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


def _celda(valor: object) -> str:
    """Evita la inyección de fórmulas al abrir el CSV en Excel (los nombres los escriben
    los apoderados): una celda que empieza con = + - @ se toma como texto."""
    texto = "" if valor is None else str(valor)
    return f"'{texto}" if texto[:1] in ("=", "+", "-", "@", "\t", "\r") else texto


# Textos del CSV: la secretaria lo abre en Excel, no debe ver los códigos internos.
_ESTADOS_CSV = {
    EstadoInscripcion.PENDIENTE_PAGO: "Falta pagar",
    EstadoInscripcion.MATRICULADA: "Matriculado",
    EstadoInscripcion.VENCIDA: "Reserva vencida",
    EstadoInscripcion.EN_REVISION: "En revisión",
    EstadoInscripcion.ANULADA: "Anulada",
}
_ESTADOS_PAGO_CSV = {
    EstadoPago.PENDIENTE: "Pendiente",
    EstadoPago.APROBADO: "Aprobado",
    EstadoPago.RECHAZADO: "Rechazado",
    EstadoPago.POR_DEVOLVER: "Por revisar",
    EstadoPago.DEVUELTO: "Devuelto",
}


def _texto_csv(textos: Mapping[Any, str], valor: str | None) -> str | None:
    return None if valor is None else textos.get(valor, valor)


def _filas_exportacion(
    db: Session,
    admin_id: int,
    sede_id: int | None,
    franja_id: int | None,
    estado: EstadoInscripcion | None,
    incluir_dni: bool,
) -> tuple[list[FilaReporte], list[InscripcionAdmin]]:
    """Filas ya formateadas para el reporte (CSV y PDF), con los mismos filtros del listado.

    El DNI solo si se pide (RF-16). Sin tabla de auditoría en la Entrega 1: al menos
    queda en el log quién exportó."""
    filtro = _filtro(db, sede_id, franja_id, estado)
    detalles = repository.buscar_inscripciones(db, filtro) if filtro else []
    filas = _admin(db, detalles)
    dnis = {d.inscripcion.id: d.alumno.dni for d in detalles}
    logger.info(
        "Exportación de inscripciones: admin=%s incluir_dni=%s filas=%s",
        admin_id,
        incluir_dni,
        len(filas),
    )
    reporte = [
        FilaReporte(
            codigo=i.codigo,
            alumno=f"{i.alumno.nombres} {i.alumno.apellidos}",
            dni=dnis.get(i.id) if incluir_dni else None,
            apoderado=f"{i.apoderado.nombres} {i.apoderado.apellidos}",
            telefono=i.apoderado.telefono,
            correo=i.apoderado.correo,
            sede=i.sede,
            categoria=i.categoria,
            horario=f"{i.hora_inicio}–{i.hora_fin}",
            nivel=i.nivel,
            dias=i.dias,
            estado=_texto_csv(_ESTADOS_CSV, i.estado) or "",
            plan=_texto_csv(TEXTO_PLAN, i.plan) or "",
            uniforme=(
                formato_soles(i.monto_uniforme_centimos) if i.monto_uniforme_centimos else None
            ),
            talla=i.talla_uniforme,
            total=formato_soles(i.monto_total_centimos),
            total_centimos=i.monto_total_centimos,
            medio_pago=_texto_csv(TEXTO_MEDIO, i.pago.medio) if i.pago else None,
            estado_pago=_texto_csv(_ESTADOS_PAGO_CSV, i.pago.estado) if i.pago else None,
            numero_operacion=i.pago.numero_operacion if i.pago else None,
            fecha_operacion=(
                i.pago.fecha_operacion.isoformat() if i.pago and i.pago.fecha_operacion else None
            ),
        )
        for i in filas
    ]
    return reporte, filas


def exportar_csv(
    db: Session,
    admin_id: int,
    sede_id: int | None,
    franja_id: int | None,
    estado: EstadoInscripcion | None,
    incluir_dni: bool,
) -> str:
    """CSV con los mismos filtros del listado. El DNI solo si se pide (RF-16)."""
    reporte, filas = _filas_exportacion(db, admin_id, sede_id, franja_id, estado, incluir_dni)

    salida = io.StringIO()
    escritor = csv.writer(salida)
    encabezado = ["Código", "Alumno"]
    if incluir_dni:
        encabezado.append("DNI")
    encabezado += [
        "Apoderado", "Teléfono", "Correo", "Sede", "Categoría", "Horario", "Nivel", "Días",
        "Estado", "Plan", "Uniforme", "Talla", "Total", "Medio de pago", "Estado del pago",
        "N.º de operación", "Fecha de operación",
    ]  # fmt: skip
    escritor.writerow(encabezado)
    for r in reporte:
        fila: list[object] = [r.codigo, r.alumno]
        if incluir_dni:
            fila.append(r.dni)
        fila += [
            r.apoderado,
            r.telefono,
            r.correo,
            r.sede,
            r.categoria,
            r.horario,
            r.nivel,
            r.dias,
            r.estado,
            r.plan,
            r.uniforme,
            r.talla,
            r.total,
            r.medio_pago,
            r.estado_pago,
            r.numero_operacion,
            r.fecha_operacion,
        ]
        escritor.writerow([_celda(valor) for valor in fila])
    # BOM: Excel reconoce las tildes y la ñ al abrir el archivo con doble clic.
    return "﻿" + salida.getvalue()


def exportar_pdf(
    db: Session,
    admin_id: int,
    sede_id: int | None,
    franja_id: int | None,
    estado: EstadoInscripcion | None,
    incluir_dni: bool,
) -> bytes:
    """Reporte PDF con formato (misma data que el CSV)."""
    reporte, _ = _filas_exportacion(db, admin_id, sede_id, franja_id, estado, incluir_dni)
    periodo = repository.periodo_vigente(db)
    datos = DatosReporte(
        filas=reporte,
        incluir_dni=incluir_dni,
        periodo=periodo.nombre if periodo else "",
        fecha_emision=repository.ahora(db).astimezone(ZONA_LIMA),
    )
    return generar_reporte_pdf(datos)


# --- Acciones sobre una inscripción ---------------------------------------------------------


def registrar_pago_manual(
    db: Session, admin_id: int, inscripcion_id: int, datos: PagoManualEntrada
) -> InscripcionAdmin:
    """Registra efectivo, Yape o transferencia y matricula al alumno."""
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

    inscripcion.estado = EstadoInscripcion.MATRICULADA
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


def asignar_horario(db: Session, inscripcion_id: int, datos: HorarioEntrada) -> InscripcionAdmin:
    """Asigna un horario de la misma franja y el nivel, y deja la inscripción ``matriculada``."""
    actual = db.get(Inscripcion, inscripcion_id)
    if actual is None:
        raise NoEncontrado("La inscripción no existe.")
    # Orden del §4.4: franja → horario → inscripción.
    repository.bloquear_franja(db, actual.franja_id)
    horario = repository.bloquear_horario(db, datos.horario_id)
    if horario is None or horario.franja_id != actual.franja_id or not horario.activo:
        raise HorarioInvalido("El horario no es de la franja de la inscripción.")
    nivel = db.get(Nivel, datos.nivel_id)
    if nivel is None or nivel.grupo_dias_id != horario.grupo_dias_id:
        raise HorarioInvalido("Los días del horario no son los del nivel elegido.")
    inscripcion = repository.bloquear_inscripcion(db, inscripcion_id)
    assert inscripcion is not None
    db.refresh(inscripcion)
    if EstadoInscripcion(inscripcion.estado) not in CON_HORARIO_ASIGNABLE:
        raise EstadoNoPermite("Solo se asigna horario a una inscripción pagada.")

    if inscripcion.horario_id != horario.id:
        capacidad = repository.capacidad_de_horario(db, horario.id)
        ocupacion = repository.ocupacion_de_horario(
            db, inscripcion.periodo_id, horario.id, excluir_inscripcion_id=inscripcion.id
        )
        if ocupacion >= capacidad:
            raise CupoAgotado("El horario ya no tiene cupos.")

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
