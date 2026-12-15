"""Rutas de inscripciones (diseño de la solución §5). Solo traducen HTTP: las reglas
están en service.py."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.db.session import DbSession
from app.modules.auth.dependencies import require_role
from app.modules.auth.models import Rol
from app.modules.auth.seguridad import ClaimsAcceso
from app.modules.inscripciones import service
from app.modules.inscripciones.models.enums import Sexo
from app.modules.inscripciones.schemas import (
    InscripcionRespuesta,
    NuevaInscripcion,
    Oferta,
    Sugerencias,
)

router = APIRouter(prefix="/inscripciones", tags=["inscripciones"])

ApoderadoDep = Annotated[ClaimsAcceso, Depends(require_role(Rol.APODERADO))]


@router.get("/oferta")
def oferta(db: DbSession) -> Oferta:
    """Público: periodo, precios vigentes, sedes, categorías, niveles y franjas con cupos."""
    return service.obtener_oferta(db)


@router.get("/oferta/sugerencias")
def sugerencias(
    db: DbSession,
    fecha_nacimiento: Annotated[date, Query()],
    sexo: Annotated[Sexo, Query()],
) -> Sugerencias:
    """Público: edad a la fecha de corte → categoría → franjas compatibles con cupo."""
    return service.obtener_sugerencias(db, fecha_nacimiento, sexo)


@router.post("", status_code=status.HTTP_201_CREATED)
def crear(datos: NuevaInscripcion, apoderado: ApoderadoDep, db: DbSession) -> InscripcionRespuesta:
    """Crea la inscripción en ``pendiente_pago`` y reserva el cupo en la franja."""
    inscripcion_id = service.crear_inscripcion(db, apoderado.usuario_id, datos)
    return service.obtener_inscripcion(db, apoderado.usuario_id, inscripcion_id)


@router.get("")
def listar(apoderado: ApoderadoDep, db: DbSession) -> list[InscripcionRespuesta]:
    """Mis inscripciones, de la más nueva a la más vieja."""
    return service.listar_inscripciones(db, apoderado.usuario_id)


@router.get("/{inscripcion_id}")
def detalle(inscripcion_id: int, apoderado: ApoderadoDep, db: DbSession) -> InscripcionRespuesta:
    """Una inscripción del apoderado. Si es de otro, 404."""
    return service.obtener_inscripcion(db, apoderado.usuario_id, inscripcion_id)
