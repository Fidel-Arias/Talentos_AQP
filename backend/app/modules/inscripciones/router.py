"""Rutas HTTP de inscripciones.

Por ahora solo el comprobante de ejemplo (VG-10), para que el equipo revise el diseño.
``GET /inscripciones/{id}/comprobante`` (dueño o admin) se agrega junto con la API de
inscripciones (VG-8), que arma ``DatosComprobante`` desde la base de datos.
"""

from fastapi import APIRouter, Response

from app.modules.inscripciones.comprobante import datos_de_ejemplo, generar_comprobante_pdf

# Solo se monta con ENTORNO=desarrollo (app.main).
router_desarrollo = APIRouter(prefix="/inscripciones", tags=["inscripciones (desarrollo)"])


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
