"""Panel admin mínimo (VG-11). Todo exige ``require_role("admin")``."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from app.db.session import DbSession, RutaTransaccional
from app.modules.auth.dependencies import require_role
from app.modules.auth.models import Rol
from app.modules.auth.seguridad import ClaimsAcceso
from app.modules.inscripciones import admin_service, captura_service, periodo_service
from app.modules.inscripciones.models.enums import EstadoInscripcion
from app.modules.inscripciones.router import respuesta_imagen
from app.modules.inscripciones.schemas import (
    AnulacionEntrada,
    CanchaAdmin,
    CapturasPendientes,
    CategoriaEntrada,
    CategoriaOferta,
    CompletarInscripcionAdmin,
    FranjaAdminRespuesta,
    FranjaEntrada,
    HorarioCanchasEntrada,
    HorarioEntrada,
    InscripcionAdmin,
    InscripcionAdminEntrada,
    NuevaFranja,
    PaginaInscripciones,
    PagoManualEntrada,
    PeriodoAdmin,
    PeriodoEntrada,
    RetiroHistorialEntrada,
    TarifaAdmin,
    TarifaEntrada,
)
from app.modules.inscripciones.service import hoy_en_lima

_solo_admin = require_role(Rol.ADMIN)
router = APIRouter(
    prefix="/inscripciones/admin",
    tags=["inscripciones (admin)"],
    dependencies=[Depends(_solo_admin)],
    route_class=RutaTransaccional,
)
AdminDep = Annotated[ClaimsAcceso, Depends(_solo_admin)]
SedeQ = Annotated[int | None, Query()]
FranjaQ = Annotated[int | None, Query()]
NivelQ = Annotated[int | None, Query()]
EstadoQ = Annotated[EstadoInscripcion | None, Query()]
ClasificacionPagoQ = Annotated[
    str | None,
    Query(pattern="^(en_revision|pagado_sin_uniforme|pagado_con_uniforme|vencida)$"),
]


@router.get("/inscripciones")
def listar(
    db: DbSession,
    sede_id: SedeQ = None,
    franja_id: FranjaQ = None,
    estado: EstadoQ = None,
    pagina: Annotated[int, Query(ge=1)] = 1,
    por_pagina: Annotated[int, Query(ge=1, le=100)] = 50,
    con_captura: bool = False,
    incluir_anuladas: bool = False,
    nivel_id: NivelQ = None,
    clasificacion_pago: ClasificacionPagoQ = None,
) -> PaginaInscripciones:
    """Inscripciones del periodo vigente, filtrables por sede, franja y estado.
    ``con_captura``: con captura del pago subida y sin pago registrado (cambio C-17)."""
    return admin_service.listar(
        db,
        sede_id,
        franja_id,
        estado,
        pagina,
        por_pagina,
        con_captura,
        incluir_anuladas,
        nivel_id,
        clasificacion_pago,
    )


@router.post("/inscripciones", status_code=201)
def crear_inscripcion(
    datos: InscripcionAdminEntrada, admin: AdminDep, db: DbSession
) -> InscripcionAdmin:
    """Crea la cuenta, reserva la franja y registra el pago ya recibido."""
    return admin_service.crear_inscripcion_admin(db, admin.usuario_id, datos)


@router.get("/inscripciones.xlsx", response_class=Response)
def exportar_excel(
    db: DbSession,
    admin: AdminDep,
    sede_id: SedeQ = None,
    franja_id: FranjaQ = None,
    estado: EstadoQ = None,
    con_captura: bool = False,
    incluir_anuladas: bool = False,
    incluir_dni: bool = False,
    nivel_id: NivelQ = None,
    clasificacion_pago: ClasificacionPagoQ = None,
) -> Response:
    """Excel con los mismos filtros; el DNI se incluye solo si se pide (RF-16)."""
    contenido = admin_service.exportar_excel(
        db,
        admin.usuario_id,
        sede_id,
        franja_id,
        estado,
        con_captura,
        incluir_anuladas,
        incluir_dni,
        nivel_id,
        clasificacion_pago,
    )
    return Response(
        content=contenido,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f'attachment; filename="inscripciones-{hoy_en_lima()}.xlsx"',
            "Cache-Control": "no-store",  # datos personales
        },
    )


@router.get("/inscripciones.pdf", response_class=Response)
def exportar_pdf(
    db: DbSession,
    admin: AdminDep,
    sede_id: SedeQ = None,
    franja_id: FranjaQ = None,
    estado: EstadoQ = None,
    con_captura: bool = False,
    incluir_anuladas: bool = False,
    incluir_dni: bool = False,
    nivel_id: NivelQ = None,
    clasificacion_pago: ClasificacionPagoQ = None,
) -> Response:
    """PDF A4 horizontal con los mismos filtros y datos que el Excel (RF-16)."""
    contenido = admin_service.exportar_pdf(
        db,
        admin.usuario_id,
        sede_id,
        franja_id,
        estado,
        con_captura,
        incluir_anuladas,
        incluir_dni,
        nivel_id,
        clasificacion_pago,
    )
    return Response(
        content=contenido,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="inscripciones-{hoy_en_lima()}.pdf"',
            "Cache-Control": "no-store",
        },
    )


@router.get("/inscripciones/capturas-pendientes")
def capturas_pendientes(db: DbSession) -> CapturasPendientes:
    """Inscripciones con captura del pago y sin pago registrado: el aviso del panel (VG-35)."""
    return admin_service.capturas_pendientes(db)


@router.get("/inscripciones/{inscripcion_id}")
def detalle(inscripcion_id: int, db: DbSession) -> InscripcionAdmin:
    return admin_service.obtener(db, inscripcion_id)


@router.patch("/inscripciones/{inscripcion_id}/datos")
def completar_inscripcion(
    inscripcion_id: int, datos: CompletarInscripcionAdmin, admin: AdminDep, db: DbSession
) -> InscripcionAdmin:
    assert admin.usuario_id
    return admin_service.completar_inscripcion_admin(db, inscripcion_id, datos)


@router.get("/inscripciones/{inscripcion_id}/capturas/{captura_id}", response_class=Response)
def captura(inscripcion_id: int, captura_id: int, db: DbSession) -> Response:
    """La captura del pago que subió el apoderado, para cotejarla antes de registrar."""
    contenido, tipo = captura_service.imagen(db, inscripcion_id, captura_id)
    return respuesta_imagen(contenido, tipo)


@router.post("/inscripciones/{inscripcion_id}/pago-manual")
def pago_manual(
    inscripcion_id: int, datos: PagoManualEntrada, admin: AdminDep, db: DbSession
) -> InscripcionAdmin:
    """Registra un pago manual y pasa la inscripción a ``pendiente_examen``."""
    return admin_service.registrar_pago_manual(db, admin.usuario_id, inscripcion_id, datos)


@router.post("/inscripciones/{inscripcion_id}/anulacion")
def anulacion(inscripcion_id: int, datos: AnulacionEntrada, db: DbSession) -> InscripcionAdmin:
    """Anula con motivo obligatorio y libera el cupo."""
    return admin_service.anular(db, inscripcion_id, datos)


@router.post("/inscripciones/{inscripcion_id}/archivar")
def archivar(
    inscripcion_id: int, datos: RetiroHistorialEntrada, admin: AdminDep, db: DbSession
) -> InscripcionAdmin:
    """Retira una reserva sin pago/captura del listado habitual, sin borrar evidencia."""
    return admin_service.archivar(db, admin.usuario_id, inscripcion_id, datos)


@router.post("/inscripciones/{inscripcion_id}/horario")
def horario(inscripcion_id: int, datos: HorarioEntrada, db: DbSession) -> InscripcionAdmin:
    """Actualiza sede, horario y nivel dentro de la categoría del alumno."""
    return admin_service.asignar_horario(db, inscripcion_id, datos)


@router.get("/tarifas")
def tarifas(db: DbSession) -> list[TarifaAdmin]:
    return admin_service.listar_tarifas(db)


@router.patch("/tarifas")
def fijar_tarifa(datos: TarifaEntrada, db: DbSession) -> list[TarifaAdmin]:
    """Nuevo precio de un concepto desde una fecha; el anterior se cierra el día previo."""
    return admin_service.fijar_tarifa(db, datos)


@router.get("/franjas")
def franjas(db: DbSession) -> list[FranjaAdminRespuesta]:
    """Todas las franjas (también las inactivas) con sus horarios."""
    return admin_service.listar_franjas(db)


@router.patch("/franjas/{franja_id}")
def cambiar_franja(franja_id: int, datos: FranjaEntrada, db: DbSession) -> FranjaAdminRespuesta:
    """Activa o desactiva una franja en la oferta, o cambia sus horas."""
    return admin_service.cambiar_franja(db, franja_id, datos)


@router.post("/franjas", status_code=201)
def crear_franja(datos: NuevaFranja, db: DbSession) -> FranjaAdminRespuesta:
    """Franja nueva con un horario por grupo de días en las canchas elegidas."""
    return admin_service.crear_franja(db, datos)


@router.patch("/horarios/{horario_id}")
def cambiar_horario(
    horario_id: int, datos: HorarioCanchasEntrada, db: DbSession
) -> FranjaAdminRespuesta:
    """Canchas de un horario (definen su cupo: 15 por cancha) o si está activo."""
    return admin_service.cambiar_horario(db, horario_id, datos)


@router.get("/categorias")
def categorias(db: DbSession) -> list[CategoriaOferta]:
    return admin_service.listar_categorias(db)


@router.patch("/categorias/{categoria_id}")
def cambiar_categoria(categoria_id: int, datos: CategoriaEntrada, db: DbSession) -> CategoriaOferta:
    """Nombre, edades y sexo de una categoría (solo afecta a las inscripciones nuevas)."""
    return admin_service.cambiar_categoria(db, categoria_id, datos)


@router.post("/categorias", status_code=201)
def crear_categoria(datos: CategoriaEntrada, db: DbSession) -> CategoriaOferta:
    return admin_service.crear_categoria(db, datos)


@router.get("/canchas")
def canchas(db: DbSession) -> list[CanchaAdmin]:
    """Canchas de cada sede, para elegir las de un horario."""
    return admin_service.listar_canchas(db)


@router.get("/periodo")
def periodo(db: DbSession) -> PeriodoAdmin:
    """El periodo vigente: fechas y si las inscripciones están abiertas."""
    return periodo_service.obtener_periodo(db)


@router.patch("/periodo")
def cambiar_periodo(datos: PeriodoEntrada, db: DbSession) -> PeriodoAdmin:
    """Cambia fechas y apertura del periodo; mueve el primer día de las inscripciones activas."""
    return periodo_service.cambiar_periodo(db, datos)
