import { describe, expect, it } from 'vitest'
import { textoEstado } from './estados'
import type { Inscripcion } from './tipos'

describe('textoEstado', () => {
  it('con la reserva vigente indica el día y la hora de Lima en que vence', () => {
    // Con reservas de hasta 48 horas, la hora sola haría creer que vence hoy.
    const inscripcion = {
      estado: 'pendiente_pago',
      reserva_expira_en: '2026-12-16T16:22:00Z',
      capturas: [] as Inscripcion['capturas'],
    } as Inscripcion
    expect(textoEstado(inscripcion)).toBe('Falta pagar · reserva hasta mié 16 dic 2026, 11:22')
    const conCaptura = {
      ...inscripcion,
      capturas: [{ id: 1, subida_en: '2026-12-15T01:00:00Z', repetida: false }],
    }
    expect(textoEstado(conCaptura)).toBe(
      'Pago en revisión · cupo guardado hasta mié 16 dic 2026, 11:22',
    )
  })
})
