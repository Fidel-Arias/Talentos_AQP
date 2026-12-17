import { formatoFecha, formatoFechaHora } from '../../lib/formato'
import type { Inscripcion } from './tipos'

/** Texto del estado tal como lo ve el apoderado (diseño de interfaces §6). */
export function textoEstado(i: Inscripcion): string {
  switch (i.estado) {
    case 'pendiente_pago':
      if (i.capturas.length > 0)
        return `Pago en revisión · cupo guardado hasta ${formatoFechaHora(i.reserva_expira_en)}`
      return `Falta pagar · reserva hasta ${formatoFechaHora(i.reserva_expira_en)}`
    case 'pendiente_examen':
      return `Pagado · Examen el ${formatoFecha(i.fecha_inicio)}, ${i.hora_inicio}`
    case 'matriculada':
      return ['Matriculado', i.nivel, i.dias].filter(Boolean).join(' · ')
    case 'vencida':
      return 'Reserva vencida'
    case 'en_revision':
      return 'Pagado · La academia te asignará un horario'
    case 'anulada':
      return i.motivo_anulacion ? `Anulada: ${i.motivo_anulacion}` : 'Anulada'
  }
}

/** La reserva de cupo sigue vigente: pendiente de pago y antes de reserva_expira_en. */
export function reservaVigente(i: Inscripcion): boolean {
  return i.estado === 'pendiente_pago' && Date.parse(i.reserva_expira_en) > Date.now()
}

/** La academia ya confirmó el pago. Subir la captura no basta: la inscripción sigue pendiente. */
export function pagoConfirmado(i: Inscripcion): boolean {
  return ['pendiente_examen', 'matriculada', 'en_revision'].includes(i.estado)
}

/** Comprobante en PDF (VG-10): las reservas vencidas y las anuladas no lo tienen. */
export function tieneComprobante(inscripcion: Inscripcion): boolean {
  return inscripcion.estado !== 'vencida' && inscripcion.estado !== 'anulada'
}
