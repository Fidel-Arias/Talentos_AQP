import { act, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import ContadorReserva from './ContadorReserva'

const en = (segundos: number) => new Date(Date.now() + segundos * 1000).toISOString()

describe('ContadorReserva', () => {
  beforeEach(() => vi.useFakeTimers())
  afterEach(() => vi.useRealTimers())

  it('por debajo de una hora muestra mm:ss', () => {
    render(<ContadorReserva expiraEn={en(1661)} />)
    const hora = screen.getByText('27:41')
    expect(hora).toHaveAttribute('datetime', 'PT27M41S')
  })

  it('con una hora o más muestra hh:mm:ss', () => {
    render(<ContadorReserva expiraEn={en(24 * 3600 - 1)} />)
    expect(screen.getByText('23:59:59')).toHaveAttribute('datetime', 'PT23H59M59S')
  })

  it('pasa de horas a minutos al bajar de una hora', () => {
    render(<ContadorReserva expiraEn={en(3601)} />)
    expect(screen.getByText('01:00:01')).toBeInTheDocument()
    act(() => {
      vi.advanceTimersByTime(2000)
    })
    expect(screen.getByText('59:59')).toHaveAttribute('datetime', 'PT59M59S')
  })

  it('al vencer avisa que la reserva venció', () => {
    render(<ContadorReserva expiraEn={en(-5)} />)
    expect(screen.getByRole('status')).toHaveTextContent('Tu reserva venció')
  })
})
