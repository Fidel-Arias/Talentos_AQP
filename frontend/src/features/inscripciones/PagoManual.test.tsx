import { fireEvent, render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { inscripcionesApi } from './api'
import PagoManual from './PagoManual'
import type { DatosPagoManual, Inscripcion, Sitio } from './tipos'

const INSCRIPCION = {
  id: 7,
  codigo: 'INS-0007',
  monto_total_centimos: 21000,
  reserva_expira_en: '2027-03-01T15:30:00Z',
  capturas: [],
} as unknown as Inscripcion

function renderizar(abierto?: boolean, inscripcion: Inscripcion = INSCRIPCION) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={queryClient}>
      <PagoManual inscripcion={inscripcion} abierto={abierto} />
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
    expect(nota).toHaveTextContent(/sube aquí la captura/i)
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

const SITIO: Sitio = { whatsapp: '51900000000', pago_en_linea: false, pago_manual: true }
const textoDe = (enlace: HTMLElement) =>
  new URL(enlace.getAttribute('href')!).searchParams.get('text')

function conYape() {
  vi.spyOn(inscripcionesApi, 'obtenerDatosPagoManual').mockResolvedValue({
    ...VACIO,
    yape: '900000000',
  })
}

describe('PagoManual: captura subida a la plataforma (cambio C-17)', () => {
  afterEach(() => vi.restoreAllMocks())

  it('sube la captura elegida y confirma el envío', async () => {
    conYape()
    const subir = vi.spyOn(inscripcionesApi, 'subirCaptura').mockResolvedValue({
      ...INSCRIPCION,
      capturas: [{ id: 1, subida_en: '2026-12-15T23:40:00Z', repetida: false }],
    })
    renderizar(true)

    const entrada = await screen.findByLabelText('Elegir captura')
    const foto = new File(['imagen'], 'yape.jpg', { type: 'image/jpeg' })
    fireEvent.change(entrada, { target: { files: [foto] } })
    fireEvent.click(screen.getByRole('button', { name: 'Enviar captura' }))

    expect(await screen.findByRole('status')).toHaveTextContent(
      'Captura enviada el mar 15 dic 2026, 18:40',
    )
    expect(subir).toHaveBeenCalledWith(7, foto) // sin canvas en jsdom: sube la original
    expect(screen.getByLabelText('Subir otra captura')).toBeInTheDocument()
  })

  it('muestra el error del servidor con un mensaje claro', async () => {
    conYape()
    const { ErrorApi } = await import('../../api/client')
    vi.spyOn(inscripcionesApi, 'subirCaptura').mockRejectedValue(
      new ErrorApi(422, { codigo: 'CAPTURA_INVALIDA', mensaje: 'x' }),
    )
    renderizar(true)

    fireEvent.change(await screen.findByLabelText('Elegir captura'), {
      target: { files: [new File(['x'], 'a.pdf', { type: 'application/pdf' })] },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Enviar captura' }))

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Sube una foto JPG, PNG o WebP de hasta 5 MB.',
    )
  })

  it('con 3 capturas ya no ofrece subir otra', async () => {
    conYape()
    const capturas = [1, 2, 3].map((id) => ({
      id,
      subida_en: '2026-12-15T23:40:00Z',
      repetida: false,
    }))
    renderizar(true, { ...INSCRIPCION, capturas })

    expect(await screen.findByRole('status')).toHaveTextContent('Captura enviada')
    expect(screen.queryByLabelText(/captura$/i)).toBeNull()
  })

  it('ya no manda la captura por WhatsApp: el enlace queda solo para dudas, sin datos del menor', async () => {
    conYape()
    vi.spyOn(inscripcionesApi, 'obtenerSitio').mockResolvedValue(SITIO)
    renderizar(true)

    const enlace = await screen.findByRole('link', {
      name: '¿Dudas con tu pago? Escríbenos por WhatsApp',
    })
    expect(screen.queryByText(/Enviar voucher por WhatsApp/)).toBeNull()
    const mensaje = textoDe(enlace)
    expect(mensaje).toContain('INS-0007')
    expect(mensaje).not.toMatch(/Ana|Pérez|DNI|7•/)
  })
})
