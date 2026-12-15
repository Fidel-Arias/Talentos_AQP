import { describe, expect, it } from 'vitest'
import { formatoFecha, formatoSoles, rangoHoras, solesACentimos } from './formato'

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

describe('solesACentimos', () => {
  it.each([
    ['200', 20000],
    ['200.5', 20050],
    ['200.05', 20005],
    ['S/ 170.00', 17000],
    [' 30,00 ', 3000],
  ])('%s → %i', (texto, centimos) => {
    expect(solesACentimos(texto)).toBe(centimos)
  })

  it.each(['', 'abc', '1.234', '-5', '10.999'])('rechaza %j', (texto) => {
    expect(solesACentimos(texto)).toBeNull()
  })
})
