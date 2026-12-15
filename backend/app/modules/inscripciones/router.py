"""Rutas de inscripciones (diseño de la solución §5). Solo traducen HTTP: las reglas
están en service.py."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response, status

from app.core.errors import CapturaInvalida
from app.db.session import DbSession, RutaTransaccional
from app.modules.auth.dependencies import require_role
from app.modules.auth.models import Rol
from app.modules.auth.seguridad import ClaimsAcceso
from app.modules.inscripciones import (
    captura_service,
    comprobante_service,
    pago_service,
    periodo_service,
    service,
)
from app.modules.inscripciones.comprobante import datos_de_ejemplo, generar_comprobante_pdf
from app.modules.inscripciones.models.captura import TAMANO_MAXIMO
from app.modules.inscripciones.models.enums import Sexo
from app.modules.inscripciones.pasarela import PasarelaPagos, obtener_pasarela
from app.modules.inscripciones.schemas import (
    InscripcionRespuesta,
    NuevaInscripcion,
    Oferta,
    PagoManualDatos,
    PreferenciaPago,
    Sitio,
    Sugerencias,
)

router = APIRouter(prefix="/inscripciones", tags=["inscripciones"], route_class=RutaTransaccional)
# Solo se monta con ENTORNO=desarrollo (app.main).
router_desarrollo = APIRouter(
    prefix="/inscripciones", tags=["inscripciones (desarrollo)"], route_class=RutaTransaccional
)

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


@router.get("/sitio")
def sitio() -> Sitio:
    """Público: WhatsApp de la academia y si hay pago en línea o manual. Va antes de
    ``/{inscripcion_id}``."""
    return periodo_service.datos_del_sitio()


@router.get("/pago-manual")
def pago_manual(_: ApoderadoDep) -> PagoManualDatos:
    """Dónde yapear o transferir (RF-11). Va antes de ``/{inscripcion_id}``."""
    return periodo_service.datos_pago_manual()


@router.get("/{inscripcion_id}")
def detalle(inscripcion_id: int, apoderado: ApoderadoDep, db: DbSession) -> InscripcionRespuesta:
    """Una inscripción del apoderado. Si es de otro, 404."""
    return service.obtener_inscripcion(db, apoderado.usuario_id, inscripcion_id)


@router.post("/{inscripcion_id}/pagos", status_code=status.HTTP_201_CREATED)
def pagar(
    inscripcion_id: int,
    apoderado: ApoderadoDep,
    db: DbSession,
    pasarela: Annotated[PasarelaPagos, Depends(obtener_pasarela)],
) -> PreferenciaPago:
    """Crea la preferencia de Checkout Pro y devuelve la URL a la que redirigir al apoderado."""
    init_point = pago_service.crear_preferencia(db, apoderado.usuario_id, inscripcion_id, pasarela)
    return PreferenciaPago(init_point=init_point)


@router.post("/{inscripcion_id}/pagos/verificar")
def verificar_pago(
    inscripcion_id: int,
    apoderado: ApoderadoDep,
    db: DbSession,
    pasarela: Annotated[PasarelaPagos, Depends(obtener_pasarela)],
) -> InscripcionRespuesta:
    """Consulta a Mercado Pago los pagos de la inscripción y los aplica (respaldo del webhook)."""
    pago_service.verificar_pagos(db, apoderado.usuario_id, inscripcion_id, pasarela)
    return service.obtener_inscripcion(db, apoderado.usuario_id, inscripcion_id)


# --- Captura del pago (cambio C-17) -------------------------------------------------------


async def cuerpo_de_imagen(request: Request) -> bytes:
    """La imagen llega como cuerpo crudo (``Content-Type: image/...``). Se corta al pasar
    los 5 MB sin leer el resto: así no se guarda en memoria un archivo enorme."""
    datos = bytearray()
    async for parte in request.stream():
        datos.extend(parte)
        if len(datos) > TAMANO_MAXIMO:
            raise CapturaInvalida()
    return bytes(datos)


def respuesta_imagen(contenido: bytes, tipo_mime: str) -> Response:
    return Response(
        content=contenido,
        media_type=tipo_mime,
        headers={
            "Content-Disposition": "inline",
            # Tiene datos personales: que no quede en cachés. Y que nunca se ejecute.
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'; sandbox",
        },
    )


@router.post("/{inscripcion_id}/capturas", status_code=status.HTTP_201_CREATED)
def subir_captura(
    inscripcion_id: int,
    apoderado: ApoderadoDep,
    db: DbSession,
    archivo: Annotated[bytes, Depends(cuerpo_de_imagen)],
) -> InscripcionRespuesta:
    """Sube la captura del Yape o de la transferencia. El admin la ve en el panel y registra
    el pago como siempre."""
    captura_service.subir(db, apoderado.usuario_id, inscripcion_id, archivo)
    return service.obtener_inscripcion(db, apoderado.usuario_id, inscripcion_id)


@router.get("/{inscripcion_id}/capturas/{captura_id}", response_class=Response)
def ver_captura(
    inscripcion_id: int, captura_id: int, apoderado: ApoderadoDep, db: DbSession
) -> Response:
    contenido, tipo = captura_service.imagen(db, inscripcion_id, captura_id, apoderado.usuario_id)
    return respuesta_imagen(contenido, tipo)


# --- Comprobante en PDF (VG-10) -----------------------------------------------------------


def respuesta_pdf(contenido: bytes, nombre_archivo: str) -> Response:
    return Response(
        content=contenido,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{nombre_archivo}"',
            # Tiene datos personales: que no quede en cachés intermedias.
            "Cache-Control": "no-store",
        },
    )


@router_desarrollo.get("/comprobante/ejemplo", response_class=Response)
def comprobante_de_ejemplo() -> Response:
    """PDF con datos ficticios para revisar el diseño del comprobante."""
    datos = datos_de_ejemplo()
    return respuesta_pdf(generar_comprobante_pdf(datos), f"comprobante-{datos.codigo}.pdf")


@router.get("/{inscripcion_id}/comprobante", response_class=Response)
def comprobante(inscripcion_id: int, apoderado: ApoderadoDep, db: DbSession) -> Response:
    """PDF del comprobante de una inscripción del apoderado. Si es de otro, 404; si está
    vencida o anulada, 409."""
    pdf, nombre = comprobante_service.comprobante_pdf(db, apoderado.usuario_id, inscripcion_id)
    return respuesta_pdf(pdf, nombre)
