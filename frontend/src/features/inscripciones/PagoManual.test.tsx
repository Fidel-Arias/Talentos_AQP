import { render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { inscripcionesApi } from './api'
import PagoManual from './PagoManual'
import type { DatosPagoManual, Inscripcion } from './tipos'

const INSCRIPCION = {
  id: 7,
  codigo: 'INS-0007',
  monto_total_centimos: 21000,
  reserva_expira_en: '2027-03-01T15:30:00Z',
} as Inscripcion

function renderizar(abierto?: boolean) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={queryClient}>
      <PagoManual inscripcion={INSCRIPCION} abierto={abierto} />
    </QueryClientProvider>,
  )
}

const VACIO: DatosPagoManual = {
  titular: null,
  yape: null,
  banco: null,
  cuenta: null,
  cci: null,
  pago_en_linea: true,
}

describe('PagoManual', () => {
  afterEach(() => vi.restoreAllMocks())

  it('muestra Yape, cuenta, CCI, titular, monto exacto y el código', async () => {
    vi.spyOn(inscripcionesApi, 'obtenerDatosPagoManual').mockResolvedValue({
      titular: 'Academia de ejemplo',
      yape: '900000000',
      banco: 'BCP',
      cuenta: '111',
      cci: '222',
      pago_en_linea: true,
    })
    renderizar()

    expect(await screen.findByText('¿Prefieres yapear o transferir directo?')).toBeInTheDocument()
    expect(screen.getByText('900000000')).toBeInTheDocument()
    expect(screen.getByText('Cuenta BCP')).toBeInTheDocument()
    expect(screen.getByText('222')).toBeInTheDocument()
    expect(screen.getByText('Academia de ejemplo')).toBeInTheDocument()
    expect(screen.getByText('S/ 210.00')).toBeInTheDocument()
    expect(screen.getByText('INS-0007')).toBeInTheDocument()
  })

  it('no muestra nada si el servidor no tiene datos configurados', async () => {
    const pedir = vi.spyOn(inscripcionesApi, 'obtenerDatosPagoManual').mockResolvedValue(VACIO)
    const { container } = renderizar()
    await vi.waitFor(() => expect(pedir).toHaveBeenCalled())
    expect(container).toBeEmptyDOMElement()
  })

  it('omite lo que no está configurado', async () => {
    vi.spyOn(inscripcionesApi, 'obtenerDatosPagoManual').mockResolvedValue({
      ...VACIO,
      yape: '900000000',
    })
    renderizar()
    expect(await screen.findByText('900000000')).toBeInTheDocument()
    expect(screen.queryByText('CCI')).not.toBeInTheDocument()
    expect(screen.queryByText('Titular')).not.toBeInTheDocument()
  })

  it('es honesto: el pago cuenta cuando la academia lo registra y el fin de la reserva es el límite', async () => {
    vi.spyOn(inscripcionesApi, 'obtenerDatosPagoManual').mockResolvedValue({
      ...VACIO,
      yape: '900000000',
    })
    renderizar()
    await screen.findByText('900000000')
    const nota = document.querySelector('.nota')
    expect(nota).toHaveTextContent(/cuenta cuando la academia lo registra/i)
    expect(nota).toHaveTextContent(/lo antes posible/i)
    expect(nota).toHaveTextContent(/voucher/i)
    expect(nota).toHaveTextContent('lun 1 mar 2027, 10:30')
    expect(nota).toHaveTextContent('INS-0007')
    expect(nota).not.toHaveTextContent(/garantiza|asegura/i)
  })

  it('plegado por defecto y abierto si se pide', async () => {
    vi.spyOn(inscripcionesApi, 'obtenerDatosPagoManual').mockResolvedValue({
      ...VACIO,
      yape: '900000000',
    })
    const { unmount } = renderizar()
    expect((await screen.findByText('900000000')).closest('details')).not.toHaveAttribute('open')
    unmount()
    renderizar(true)
    expect((await screen.findByText('900000000')).closest('details')).toHaveAttribute('open')
    expect(screen.getByText('Cómo pagar: Yape o transferencia')).toBeInTheDocument()
  })
})
