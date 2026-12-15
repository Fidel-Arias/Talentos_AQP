import { fireEvent, render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { adminApi } from './api'
import PeriodoAdmin from './PeriodoAdmin'
import type { Periodo } from './tipos'

const PERIODO: Periodo = {
  id: 1,
  nombre: '2027',
  fecha_inicio_clases: '2027-03-01',
  fecha_corte_edad: '2027-03-01',
  fecha_fin: '2027-12-20',
  minutos_reserva: 30,
  inscripciones_abiertas: true,
}

function renderizar() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={queryClient}>
      <PeriodoAdmin />
    </QueryClientProvider>,
  )
}

describe('PeriodoAdmin', () => {
  afterEach(() => vi.restoreAllMocks())

  it('cambia el inicio de clases y cierra las inscripciones', async () => {
    vi.spyOn(adminApi, 'obtenerPeriodo').mockResolvedValue(PERIODO)
    const cambiar = vi
      .spyOn(adminApi, 'cambiarPeriodo')
      .mockImplementation(async (datos) => ({ ...PERIODO, ...datos }))
    renderizar()

    const inicio = await screen.findByLabelText('Inicio de clases (día del examen)')
    fireEvent.change(inicio, { target: { value: '2027-01-04' } })
    fireEvent.change(screen.getByLabelText('Fecha de corte de edad'), {
      target: { value: '2027-01-04' },
    })
    fireEvent.click(screen.getByLabelText('Inscripciones abiertas'))
    fireEvent.click(screen.getByRole('button', { name: 'Guardar' }))

    expect(await screen.findByText('Periodo guardado.')).toBeInTheDocument()
    expect(cambiar).toHaveBeenCalledWith({
      fecha_inicio_clases: '2027-01-04',
      fecha_corte_edad: '2027-01-04',
      fecha_fin: '2027-12-20',
      minutos_reserva: 30,
      inscripciones_abiertas: false,
    })
    expect(screen.getByText(/Inscripciones cerradas/)).toBeInTheDocument()
  })

  it('no envía si el fin es anterior al inicio', async () => {
    vi.spyOn(adminApi, 'obtenerPeriodo').mockResolvedValue(PERIODO)
    const cambiar = vi.spyOn(adminApi, 'cambiarPeriodo')
    renderizar()

    fireEvent.change(await screen.findByLabelText('Fin del periodo'), {
      target: { value: '2027-02-01' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Guardar' }))

    expect(screen.getByRole('alert')).toHaveTextContent('posterior al inicio')
    expect(cambiar).not.toHaveBeenCalled()
  })

  it('cambia los minutos de reserva y explica cuándo conviene 24 horas', async () => {
    vi.spyOn(adminApi, 'obtenerPeriodo').mockResolvedValue(PERIODO)
    const cambiar = vi
      .spyOn(adminApi, 'cambiarPeriodo')
      .mockImplementation(async (datos) => ({ ...PERIODO, ...datos }))
    renderizar()

    const campo = await screen.findByLabelText('Duración de la reserva (minutos)')
    expect(campo).toHaveValue(30)
    expect(campo).toHaveAttribute('min', '10')
    expect(campo).toHaveAttribute('max', '1440')
    expect(screen.getByText(/1440 \(24 horas\)/)).toHaveTextContent(/pagos manuales/)
    expect(screen.getByText(/1440 \(24 horas\)/)).toHaveTextContent(
      /solo afecta a las reservas nuevas/,
    )
    fireEvent.change(campo, { target: { value: '1440' } })
    fireEvent.click(screen.getByRole('button', { name: 'Guardar' }))

    expect(await screen.findByText('Periodo guardado.')).toBeInTheDocument()
    expect(cambiar).toHaveBeenCalledWith(expect.objectContaining({ minutos_reserva: 1440 }))
  })

  it.each(['9', '1441', '', '30.5'])('no envía %j minutos de reserva', async (valor) => {
    vi.spyOn(adminApi, 'obtenerPeriodo').mockResolvedValue(PERIODO)
    const cambiar = vi.spyOn(adminApi, 'cambiarPeriodo')
    renderizar()

    fireEvent.change(await screen.findByLabelText('Duración de la reserva (minutos)'), {
      target: { value: valor },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Guardar' }))

    expect(screen.getByRole('alert')).toHaveTextContent('entre 10 y 1440 minutos')
    expect(cambiar).not.toHaveBeenCalled()
  })
})
