"""Comprobante de matrícula del apoderado (VG-10): arma los datos desde la inscripción.

El PDF lo genera ``comprobante.py`` sin tocar la base; aquí solo se buscan y validan los
datos. Una inscripción ajena responde igual que una inexistente (404).
"""

from sqlalchemy.orm import Session

from app.core.errors import EstadoNoPermite, NoEncontrado
from app.modules.inscripciones import repository
from app.modules.inscripciones.comprobante import (
    ZONA_LIMA,
    DatosComprobante,
    generar_comprobante_pdf,
)
from app.modules.inscripciones.models.enums import (
    EstadoInscripcion,
    EstadoPago,
    MedioPago,
    Plan,
)
from app.modules.inscripciones.service import codigo_de, respuesta_de

# Ya pagó: el cupo es suyo y solo falta el examen o ya está matriculado.
_PAGADAS = {EstadoInscripcion.PENDIENTE_EXAMEN, EstadoInscripcion.MATRICULADA}
# Sin cupo reservado: no hay nada que presentar en la academia.
_SIN_COMPROBANTE = {EstadoInscripcion.VENCIDA, EstadoInscripcion.ANULADA}


def comprobante_pdf(db: Session, apoderado_id: int, inscripcion_id: int) -> tuple[bytes, str]:
    """Devuelve el PDF y el nombre del archivo ("comprobante-INS-0007.pdf")."""
    filtro = repository.FiltroInscripciones(
        apoderado_id=apoderado_id, inscripcion_id=inscripcion_id
    )
    encontrados = repository.buscar_inscripciones(db, filtro)
    if not encontrados:
        raise NoEncontrado("La inscripción no existe.")
    detalle = encontrados[0]
    ahora = repository.ahora(db)
    # El estado como lo ve el usuario: una reserva expirada ya cuenta como vencida.
    estado = respuesta_de(detalle, ahora).estado
    if estado in _SIN_COMPROBANTE:
        raise EstadoNoPermite("Esta inscripción está vencida o anulada y no tiene comprobante.")

    inscripcion, alumno = detalle.inscripcion, detalle.alumno
    pago = repository.pagos_por_inscripcion(db, [inscripcion.id]).get(inscripcion.id)
    aprobado = pago is not None and pago.estado == EstadoPago.APROBADO
    datos = DatosComprobante(
        codigo=codigo_de(inscripcion.id),
        alumno=f"{alumno.nombres or ''} {alumno.apellidos or ''}".strip(),
        dni=alumno.dni or "",
        sede=detalle.sede,
        categoria=detalle.categoria,
        hora_inicio=detalle.hora_inicio,
        hora_fin=detalle.hora_fin,
        fecha_inicio=inscripcion.fecha_inicio,
        plan=Plan(inscripcion.plan),
        matricula_centimos=inscripcion.monto_matricula_centimos,
        plan_centimos=inscripcion.monto_plan_centimos,
        medio_pago=MedioPago(pago.medio) if aprobado and pago is not None else None,
        pagado=estado in _PAGADAS,
        fecha_emision=ahora.astimezone(ZONA_LIMA),
        nivel=detalle.nivel,
        dias=detalle.dias,
        uniforme_centimos=inscripcion.monto_uniforme_centimos,
        talla_uniforme=inscripcion.talla_uniforme,
    )
    return generar_comprobante_pdf(datos), f"comprobante-{datos.codigo}.pdf"
