"""Panel admin mínimo (VG-11). Todo exige ``require_role("admin")``."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from app.db.session import DbSession
from app.modules.auth.dependencies import require_role
from app.modules.auth.models import Rol
from app.modules.auth.seguridad import ClaimsAcceso
from app.modules.inscripciones import admin_service, periodo_service
from app.modules.inscripciones.models.enums import EstadoInscripcion
from app.modules.inscripciones.schemas import (
    AnulacionEntrada,
    FranjaAdminRespuesta,
    FranjaEntrada,
    HorarioEntrada,
    InscripcionAdmin,
    PaginaInscripciones,
    PagoManualEntrada,
    PeriodoAdmin,
    PeriodoEntrada,
    TarifaAdmin,
    TarifaEntrada,
)
from app.modules.inscripciones.service import hoy_en_lima

_solo_admin = require_role(Rol.ADMIN)
router = APIRouter(
    prefix="/inscripciones/admin",
    tags=["inscripciones (admin)"],
    dependencies=[Depends(_solo_admin)],
)
AdminDep = Annotated[ClaimsAcceso, Depends(_solo_admin)]
SedeQ = Annotated[int | None, Query()]
FranjaQ = Annotated[int | None, Query()]
EstadoQ = Annotated[EstadoInscripcion | None, Query()]


@router.get("/inscripciones")
def listar(
    db: DbSession,
    sede_id: SedeQ = None,
    franja_id: FranjaQ = None,
    estado: EstadoQ = None,
    pagina: Annotated[int, Query(ge=1)] = 1,
    por_pagina: Annotated[int, Query(ge=1, le=100)] = 50,
) -> PaginaInscripciones:
    """Inscripciones del periodo vigente, filtrables por sede, franja y estado."""
    return admin_service.listar(db, sede_id, franja_id, estado, pagina, por_pagina)


@router.get("/inscripciones.csv", response_class=Response)
def exportar(
    db: DbSession,
    admin: AdminDep,
    sede_id: SedeQ = None,
    franja_id: FranjaQ = None,
    estado: EstadoQ = None,
    incluir_dni: bool = False,
) -> Response:
    """Los mismos filtros del listado. Sin DNI salvo ``incluir_dni=true`` (RF-16)."""
    contenido = admin_service.exportar_csv(
        db, admin.usuario_id, sede_id, franja_id, estado, incluir_dni
    )
    return Response(
        content=contenido,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="inscripciones-{hoy_en_lima()}.csv"',
            "Cache-Control": "no-store",  # datos personales
        },
    )


@router.get("/inscripciones/{inscripcion_id}")
def detalle(inscripcion_id: int, db: DbSession) -> InscripcionAdmin:
    return admin_service.obtener(db, inscripcion_id)


@router.post("/inscripciones/{inscripcion_id}/pago-manual")
def pago_manual(
    inscripcion_id: int, datos: PagoManualEntrada, admin: AdminDep, db: DbSession
) -> InscripcionAdmin:
    """Registra un Yape directo o una transferencia y pasa a ``pendiente_examen``."""
    return admin_service.registrar_pago_manual(db, admin.usuario_id, inscripcion_id, datos)


@router.post("/inscripciones/{inscripcion_id}/anulacion")
def anulacion(inscripcion_id: int, datos: AnulacionEntrada, db: DbSession) -> InscripcionAdmin:
    """Anula con motivo obligatorio y libera el cupo."""
    return admin_service.anular(db, inscripcion_id, datos)


@router.post("/inscripciones/{inscripcion_id}/horario")
def horario(inscripcion_id: int, datos: HorarioEntrada, db: DbSession) -> InscripcionAdmin:
    """Asigna un horario de la misma franja (mientras no exista la vista del entrenador)."""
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
    """Activa o desactiva una franja en la oferta."""
    return admin_service.cambiar_franja(db, franja_id, datos.activa)


@router.get("/periodo")
def periodo(db: DbSession) -> PeriodoAdmin:
    """El periodo vigente: fechas y si las inscripciones están abiertas."""
    return periodo_service.obtener_periodo(db)


@router.patch("/periodo")
def cambiar_periodo(datos: PeriodoEntrada, db: DbSession) -> PeriodoAdmin:
    """Cambia fechas y apertura del periodo; mueve el primer día de las inscripciones activas."""
    return periodo_service.cambiar_periodo(db, datos)
