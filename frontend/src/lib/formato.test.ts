import { describe, expect, it } from 'vitest'
import { formatoFecha, formatoSoles, rangoHoras } from './formato'

describe('formatos', () => {
  it('muestra montos en soles con dos decimales', () => {
    expect(formatoSoles(17000)).toBe('S/ 170.00')
    expect(formatoSoles(20050)).toBe('S/ 200.50')
  })

  it('muestra la fecha sin desfase de zona horaria', () => {
    expect(formatoFecha('2027-03-01')).toBe('lun 1 mar 2027')
  })

  it('arma el rango de horas', () => {
    expect(rangoHoras('08:00', '09:30')).toBe('08:00–09:30')
  })
})
