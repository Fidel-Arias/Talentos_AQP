import { fireEvent, render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ErrorApi } from '../../api/client'
import { inscripcionesApi } from './api'
import OpcionesDePago from './OpcionesDePago'
import type { DatosPagoManual, Inscripcion, Sitio } from './tipos'

const INSCRIPCION = {
  id: 7,
  codigo: 'INS-0007',
  monto_total_centimos: 21000,
  reserva_expira_en: '2027-03-01T15:30:00Z',
  capturas: [] as Inscripcion['capturas'],
} as Inscripcion

const CON_YAPE: DatosPagoManual = {
  titular: null,
  yape: '900000000',
  banco: null,
  cuenta: null,
  cci: null,
  pago_en_linea: true,
}

function renderizar(props: { enResumen?: boolean; conManualPlegado?: boolean } = {}) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <OpcionesDePago inscripcion={INSCRIPCION} {...props} />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

const datos = (d: DatosPagoManual) =>
  vi.spyOn(inscripcionesApi, 'obtenerDatosPagoManual').mockResolvedValue(d)

const BOTON = { name: 'Pagar S/ 210.00' }

describe('OpcionesDePago', () => {
  afterEach(() => vi.restoreAllMocks())

  it('mientras cargan los datos no muestra el botón de Mercado Pago', () => {
    vi.spyOn(inscripcionesApi, 'obtenerDatosPagoManual').mockReturnValue(new Promise(() => {}))
    renderizar({ enResumen: true })
    expect(screen.getByRole('status')).toHaveTextContent('Cargando cómo pagar…')
    expect(screen.queryByRole('button', { name: /Pagar/ })).not.toBeInTheDocument()
  })

  it('si los datos no cargan avisa, ofrece reintentar y no muestra el botón', async () => {
    const pedir = vi
      .spyOn(inscripcionesApi, 'obtenerDatosPagoManual')
      .mockRejectedValueOnce(new ErrorApi(500, { codigo: 'X', mensaje: 'x' }))
    vi.spyOn(inscripcionesApi, 'obtenerSitio').mockResolvedValue({
      whatsapp: '51999888777',
      pago_en_linea: false,
      pago_manual: true,
    })
    renderizar()
    expect(await screen.findByRole('alert')).toHaveTextContent(/No pudimos cargar cómo pagar/)
    expect(screen.queryByRole('button', { name: /Pagar/ })).not.toBeInTheDocument()
    expect(await screen.findByRole('link', { name: 'Escribir por WhatsApp' })).toBeInTheDocument()

    pedir.mockResolvedValue({ ...CON_YAPE, pago_en_linea: false })
    fireEvent.click(screen.getByRole('button', { name: 'Reintentar' }))
    expect(await screen.findByText('900 000 000')).toBeVisible()
  })

  it('con pago en línea muestra el botón y, debajo, la tarjeta de Yape abierta', async () => {
    datos(CON_YAPE)
    renderizar({ enResumen: true })
    expect(await screen.findByText('900 000 000')).toBeVisible()
    expect(screen.getByText('900 000 000').closest('details')).toBeNull()
    expect(screen.getByRole('button', BOTON)).toBeInTheDocument()
    expect(screen.getByText(/Pagas con Yape o tarjeta en Mercado Pago/)).toBeInTheDocument()
  })

  it('con pago en línea y sin conManualPlegado solo muestra el botón', async () => {
    const pedir = datos(CON_YAPE)
    renderizar({ conManualPlegado: false })
    await vi.waitFor(() => expect(pedir).toHaveBeenCalled())
    expect(await screen.findByRole('button', BOTON)).toBeInTheDocument()
    expect(screen.queryByText('900 000 000')).not.toBeInTheDocument()
  })

  it('sin pago en línea no hay botón y la tarjeta de Yape se ve sin desplegar nada', async () => {
    datos({ ...CON_YAPE, pago_en_linea: false })
    renderizar({ enResumen: true, conManualPlegado: false })
    expect(await screen.findByText('900 000 000')).toBeVisible()
    expect(screen.queryByRole('button', { name: /Pagar/ })).not.toBeInTheDocument()
    expect(screen.getByText('900 000 000').closest('details')).toBeNull()
    expect(screen.queryByText(/Mercado Pago/)).not.toBeInTheDocument()
  })

  it('con Yape no muestra cuenta ni CCI', async () => {
    datos({
      ...CON_YAPE,
      pago_en_linea: false,
      banco: 'Banco de ejemplo',
      cuenta: '111-222',
      cci: '33344455566677788899',
    })
    renderizar()
    await screen.findByText('900 000 000')
    expect(screen.queryByText(/111-222|33344455566677788899|CCI|Banco de ejemplo/)).toBeNull()
  })

  it('sin Yape pero con cuenta mantiene el pago manual de siempre', async () => {
    datos({
      ...CON_YAPE,
      yape: null,
      pago_en_linea: false,
      banco: 'Banco de ejemplo',
      cuenta: '111-222',
    })
    renderizar()
    expect(await screen.findByText('111-222')).toBeVisible()
    expect(screen.getByText('111-222').closest('details')).toHaveAttribute('open')
  })

  it('sin ninguna opción configurada dice que la academia indicará cómo pagar', async () => {
    datos({ ...CON_YAPE, yape: null, pago_en_linea: false })
    renderizar()
    expect(await screen.findByText(/La academia te indicará cómo pagar/)).toBeInTheDocument()
    expect(screen.getByText(/comunícate con ella/i)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Pagar/ })).not.toBeInTheDocument()
  })

  it('con pago en línea y sin datos manuales solo muestra el botón', async () => {
    datos({ ...CON_YAPE, yape: null })
    renderizar()
    expect(await screen.findByRole('button', BOTON)).toBeInTheDocument()
    expect(screen.queryByText(/yapear o transferir/)).not.toBeInTheDocument()
  })
})

describe('OpcionesDePago: contacto por WhatsApp', () => {
  afterEach(() => vi.restoreAllMocks())

  const SITIO: Sitio = { whatsapp: '51900000000', pago_en_linea: false, pago_manual: false }

  it('sin ninguna opción de pago ofrece escribir con el código de la inscripción', async () => {
    datos({ ...CON_YAPE, yape: null, pago_en_linea: false })
    vi.spyOn(inscripcionesApi, 'obtenerSitio').mockResolvedValue(SITIO)
    renderizar()

    const enlace = await screen.findByRole('link', { name: 'Escribir por WhatsApp' })
    const mensaje = new URL(enlace.getAttribute('href')!).searchParams.get('text')
    expect(mensaje).toContain('INS-0007')
  })

  it('con una opción de pago configurada no ofrece el contacto aquí', async () => {
    datos({ ...CON_YAPE, pago_en_linea: false })
    vi.spyOn(inscripcionesApi, 'obtenerSitio').mockResolvedValue(SITIO)
    renderizar()

    await screen.findByText('900 000 000')
    expect(screen.queryByRole('link', { name: 'Escribir por WhatsApp' })).toBeNull()
  })

  it('sin número de WhatsApp el aviso queda como antes', async () => {
    datos({ ...CON_YAPE, yape: null, pago_en_linea: false })
    vi.spyOn(inscripcionesApi, 'obtenerSitio').mockResolvedValue({ ...SITIO, whatsapp: null })
    renderizar()

    await screen.findByText(/La academia te indicará cómo pagar/)
    await new Promise((r) => setTimeout(r, 20))
    expect(screen.queryByRole('link')).toBeNull()
  })
})
