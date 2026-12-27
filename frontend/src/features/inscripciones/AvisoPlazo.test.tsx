import { act, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import AvisoPlazo, { AvisoAntesDeReservar } from './AvisoPlazo'
import type { Inscripcion } from './tipos'

const CAPTURA = { id: 1, subida_en: '2026-12-18T01:00:00Z', repetida: false }
const con = (reserva_expira_en: string, capturas: Inscripcion['capturas'] = []) =>
  ({ reserva_expira_en, capturas }) as Inscripcion

describe('AvisoPlazo', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    vi.setSystemTime('2026-12-18T01:00:00Z') // jue 17 dic, 20:00 en Lima (ya es 18 en UTC)
  })
  afterEach(() => vi.useRealTimers())

  it('antes de reservar dice que se paga hoy, con la fecha de Lima', () => {
    render(<AvisoAntesDeReservar />)
    expect(screen.getByText('Si no pagas hoy, no se reserva tu cupo')).toBeInTheDocument()
    expect(screen.getByText(/hoy jue 17 dic, 11:59 p\. m\./)).toBeInTheDocument()
  })

  it('sin captura avisa el plazo y cuenta el tiempo que queda', () => {
    render(<AvisoPlazo inscripcion={con('2026-12-18T04:59:59.999Z')} />)
    expect(screen.getByText('Si no pagas, no se reserva tu cupo')).toBeInTheDocument()
    expect(screen.getByText(/hoy jue 17 dic, 11:59 p\. m\./)).toBeInTheDocument()
    expect(screen.getByText('03:59:59')).toHaveAttribute('datetime', 'PT3H59M59S')
    act(() => {
      vi.advanceTimersByTime(3 * 3600 * 1000)
    })
    expect(screen.getByText('59:59')).toBeInTheDocument()
  })

  it('con una reserva que vence otro día no dice "hoy"', () => {
    render(<AvisoPlazo inscripcion={con('2026-12-19T15:30:00Z')} />)
    expect(screen.getByText('sáb 19 dic, 10:30 a. m.')).toBeInTheDocument()
  })

  it('con la captura enviada deja de pedir el pago y dice hasta cuándo guarda el cupo', () => {
    render(<AvisoPlazo inscripcion={con('2026-12-20T01:00:00Z', [CAPTURA])} />)
    expect(screen.getByRole('status')).toHaveTextContent('Recibimos tu captura')
    expect(screen.getByRole('status')).toHaveTextContent('sáb 19 dic, 8:00 p. m.')
    expect(screen.queryByText(/Si no pagas/)).not.toBeInTheDocument()
  })

  it('al vencer avisa que la reserva venció', () => {
    render(<AvisoPlazo inscripcion={con('2026-12-18T00:59:55Z')} />)
    expect(screen.getByRole('status')).toHaveTextContent('Tu reserva venció')
  })
})
