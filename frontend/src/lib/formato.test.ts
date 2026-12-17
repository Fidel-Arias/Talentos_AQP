import { describe, expect, it } from 'vitest'
import {
  formatoFecha,
  formatoFechaHora,
  formatoSoles,
  rangoHoras,
  relojDeCuenta,
  solesACentimos,
} from './formato'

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

describe('relojDeCuenta', () => {
  it.each([
    [0, '00:00', 'PT0M0S'],
    [41, '00:41', 'PT0M41S'],
    [1661, '27:41', 'PT27M41S'],
    [3599, '59:59', 'PT59M59S'],
    [3600, '01:00:00', 'PT1H0M0S'],
    [86399, '23:59:59', 'PT23H59M59S'],
    [86400, '24:00:00', 'PT24H0M0S'],
  ])('%i s → %s (%s)', (segundos, texto, iso) => {
    expect(relojDeCuenta(segundos)).toEqual({ texto, iso })
  })
})

describe('formatoFechaHora', () => {
  it('muestra el día y la hora de Lima', () => {
    expect(formatoFechaHora('2027-03-01T15:30:00Z')).toBe('lun 1 mar 2027, 10:30')
    expect(formatoFechaHora('2027-03-02T03:05:00Z')).toBe('lun 1 mar 2027, 22:05')
  })
})
