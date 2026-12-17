"""Captura del pago por Yape o transferencia subida por el apoderado (cambio C-17).

El admin sigue registrando el pago con el número de operación. Subirla a tiempo mantiene el
cupo mientras la academia revisa (C-19).
Aquí solo se valida, limpia y guarda la imagen, y se entrega a su dueño o a un admin.
"""

import hashlib
import io
from collections.abc import Sequence
from datetime import timedelta
from typing import NamedTuple

from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy.orm import Session

from app.core.errors import CapturaInvalida, EstadoNoPermite, LimiteCapturas, NoEncontrado
from app.modules.inscripciones import repository
from app.modules.inscripciones.models import CapturaPago, Periodo
from app.modules.inscripciones.models.captura import (
    MAXIMO_POR_INSCRIPCION,
    TAMANO_MAXIMO,
)
from app.modules.inscripciones.models.enums import EstadoInscripcion
from app.modules.inscripciones.schemas import CapturaResumen
from app.modules.inscripciones.service import bloquear, estado_efectivo

# Una captura de celular tiene unos 3 MP; 40 MP deja margen y frena las "bombas" de píxeles.
PIXELES_MAXIMOS = 40_000_000
# Todo se guarda como WebP de 1600 px de lado como máximo: una captura de celular queda en
# unos 60-150 KB y el número de operación se sigue leyendo bien.
LADO_MAXIMO = 1600
CALIDAD_WEBP = 80
_ESTADOS_SIN_PAGO = (EstadoInscripcion.PENDIENTE_PAGO, EstadoInscripcion.VENCIDA)


class ImagenLimpia(NamedTuple):
    contenido: bytes
    tipo_mime: str
    sha256: str


def _formato_por_firma(datos: bytes) -> str | None:
    """Formato según los primeros bytes; la extensión y el Content-Type no cuentan."""
    if datos.startswith(b"\xff\xd8\xff"):
        return "JPEG"
    if datos.startswith(b"\x89PNG\r\n\x1a\n"):
        return "PNG"
    if datos[:4] == b"RIFF" and datos[8:12] == b"WEBP":
        return "WEBP"
    return None


def limpiar_imagen(datos: bytes) -> ImagenLimpia:
    """Valida la imagen y la vuelve a codificar como WebP: pesa menos en la base y se
    descartan el EXIF (con el GPS) y cualquier contenido extra pegado al archivo."""
    if not datos or len(datos) > TAMANO_MAXIMO:
        raise CapturaInvalida()
    formato = _formato_por_firma(datos)
    if formato is None:
        raise CapturaInvalida()
    try:
        with Image.open(io.BytesIO(datos)) as original:
            if original.format != formato:
                raise CapturaInvalida()
            ancho, alto = original.size
            if ancho * alto > PIXELES_MAXIMOS:
                raise CapturaInvalida()
            imagen = ImageOps.exif_transpose(original)  # respeta la orientación del celular
            imagen.thumbnail((LADO_MAXIMO, LADO_MAXIMO))
            if imagen.mode not in ("RGB", "RGBA"):
                imagen = imagen.convert("RGBA" if "A" in imagen.getbands() else "RGB")
            salida = io.BytesIO()
            imagen.save(salida, "WEBP", quality=CALIDAD_WEBP, method=6)
    except CapturaInvalida:
        raise
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as error:
        raise CapturaInvalida() from error
    contenido = salida.getvalue()
    if len(contenido) > TAMANO_MAXIMO:
        raise CapturaInvalida()
    return ImagenLimpia(contenido, "image/webp", hashlib.sha256(datos).hexdigest())


def subir(db: Session, apoderado_id: int, inscripcion_id: int, datos: bytes) -> None:
    """Guarda la captura en una inscripción del apoderado que aún no tiene el pago registrado."""
    imagen = limpiar_imagen(datos)  # antes de bloquear: no se retiene la fila mientras tanto
    if not repository.es_del_apoderado(db, inscripcion_id, apoderado_id):
        raise NoEncontrado("La inscripción no existe.")
    inscripcion = bloquear(db, inscripcion_id)
    estado = estado_efectivo(db, inscripcion)
    if estado not in _ESTADOS_SIN_PAGO:
        raise EstadoNoPermite("La inscripción ya tiene su pago registrado o está anulada.")
    previas = repository.contar_capturas(db, inscripcion_id)
    if previas >= MAXIMO_POR_INSCRIPCION:
        raise LimiteCapturas()
    if previas == 0 and estado is EstadoInscripcion.PENDIENTE_PAGO:
        # La familia cumplió el plazo (C-19): el cupo se mantiene mientras la academia revisa.
        # Solo con la primera captura, para que subir otra no alargue la reserva.
        periodo = db.get_one(Periodo, inscripcion.periodo_id)
        revision = repository.ahora(db) + timedelta(minutes=periodo.minutos_reserva)
        inscripcion.reserva_expira_en = max(inscripcion.reserva_expira_en, revision)
    db.add(
        CapturaPago(
            inscripcion_id=inscripcion_id,
            subida_por=apoderado_id,
            contenido=imagen.contenido,
            tipo_mime=imagen.tipo_mime,
            tamano_bytes=len(imagen.contenido),
            sha256=imagen.sha256,
        )
    )
    db.flush()


def imagen(
    db: Session, inscripcion_id: int, captura_id: int, apoderado_id: int | None = None
) -> tuple[bytes, str]:
    """La imagen de una captura. ``apoderado_id``: solo si es suya (si no, 404)."""
    if apoderado_id is not None and not repository.es_del_apoderado(
        db, inscripcion_id, apoderado_id
    ):
        raise NoEncontrado("La captura no existe.")
    captura = repository.captura(db, inscripcion_id, captura_id)
    if captura is None:
        raise NoEncontrado("La captura no existe.")
    return captura.contenido, captura.tipo_mime


def resumenes(
    db: Session, inscripcion_ids: Sequence[int], marcar_repetidas: bool = False
) -> dict[int, list[CapturaResumen]]:
    """Capturas de cada inscripción, sin la imagen. ``marcar_repetidas``: solo para el admin."""
    capturas = repository.capturas_de(db, inscripcion_ids)
    repetidas: set[str] = set()
    if marcar_repetidas and capturas:
        repetidas = repository.sha256_en_otras_inscripciones(db, capturas)
    resultado: dict[int, list[CapturaResumen]] = {}
    for c in capturas:
        resultado.setdefault(c.inscripcion_id, []).append(
            CapturaResumen(id=c.id, subida_en=c.subida_en, repetida=c.sha256 in repetidas)
        )
    return resultado
