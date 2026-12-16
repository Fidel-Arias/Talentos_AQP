import { fireEvent, render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { inscripcionesApi } from './api'
import { ENLACE_GRUPO_WHATSAPP } from './GrupoWhatsapp'
import TarjetaYape from './TarjetaYape'
import type { DatosPagoManual, Inscripcion, Sitio } from './tipos'
import { agruparNumero } from './yape'

const INSCRIPCION = {
  id: 7,
  codigo: 'INS-0007',
  monto_total_centimos: 21000,
  reserva_expira_en: '2027-03-01T15:30:00Z',
  alumno: { nombres: 'Lucía', apellidos: 'Pérez Ejemplo' },
  capturas: [],
} as unknown as Inscripcion

const CON_CAPTURA: Inscripcion = {
  ...INSCRIPCION,
  capturas: [{ id: 1, subida_en: '2026-12-15T23:40:00Z', repetida: false }],
}

const DATOS: DatosPagoManual = {
  titular: 'Academia de ejemplo',
  yape: '999888777',
  banco: null,
  cuenta: null,
  cci: null,
  pago_en_linea: false,
}

const SITIO: Sitio = { whatsapp: '51999888777', pago_en_linea: false, pago_manual: true }

function renderizar(
  props: { inscripcion?: Inscripcion; urlQr?: string | null; urlLogo?: string | null } = {},
) {
  vi.spyOn(inscripcionesApi, 'obtenerDatosPagoManual').mockResolvedValue(DATOS)
  vi.spyOn(inscripcionesApi, 'obtenerSitio').mockResolvedValue(SITIO)
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={queryClient}>
      <TarjetaYape inscripcion={INSCRIPCION} urlQr={null} urlLogo={null} {...props} />
    </QueryClientProvider>,
  )
}

describe('agruparNumero', () => {
  it('agrupa un celular de 9 dígitos de 3 en 3', () => {
    expect(agruparNumero('999888777')).toBe('999 888 777')
  })

  it('deja igual lo que no es un celular de 9 dígitos', () => {
    expect(agruparNumero('12345')).toBe('12345')
  })
})

describe('TarjetaYape', () => {
  afterEach(() => vi.restoreAllMocks())

  it('muestra el titular y el número agrupado', async () => {
    renderizar()
    expect(await screen.findByText('Academia de ejemplo')).toBeInTheDocument()
    expect(screen.getByText('999 888 777')).toBeInTheDocument()
  })

  it('solo pide escanear el QR cuando la imagen existe', async () => {
    const { unmount } = renderizar()
    expect(await screen.findByText('Yapea al número de la academia.')).toBeInTheDocument()
    expect(screen.queryByText(/Escanea el QR/)).not.toBeInTheDocument()
    unmount()
    renderizar({ urlQr: '/qr.png' })
    expect(await screen.findByText(/Escanea el QR/)).toBeInTheDocument()
  })

  it('copia el número sin espacios', async () => {
    const writeText = vi.fn().mockResolvedValue(undefined)
    Object.assign(navigator, { clipboard: { writeText } })
    renderizar()
    fireEvent.click(await screen.findByRole('button', { name: 'Copiar número de Yape' }))
    await vi.waitFor(() => expect(writeText).toHaveBeenCalledWith('999888777'))
  })

  it('muestra el monto exacto y el código con su botón de copiar', async () => {
    const writeText = vi.fn().mockResolvedValue(undefined)
    Object.assign(navigator, { clipboard: { writeText } })
    renderizar()
    expect(await screen.findByText('Monto exacto')).toBeInTheDocument()
    expect(screen.getByText('S/ 210.00')).toBeInTheDocument()
    expect(screen.getByText('INS-0007')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Copiar código' }))
    await vi.waitFor(() => expect(writeText).toHaveBeenCalledWith('INS-0007'))
  })

  it('explica el pago en tres pasos numerados', async () => {
    renderizar()
    await screen.findByText('999 888 777')
    const lista = screen.getByRole('list')
    expect(lista.tagName).toBe('OL')
    expect(screen.getAllByRole('listitem')).toHaveLength(3)
  })

  it('el tercer paso es subir la captura aquí mismo, no por WhatsApp (cambio C-17)', async () => {
    renderizar()
    await screen.findByText('999 888 777')
    expect(screen.getAllByRole('listitem')[2]).toHaveTextContent('Sube aquí la captura del pago.')
    expect(screen.getByRole('region', { name: 'Captura del pago' })).toBeInTheDocument()
    expect(screen.getByLabelText('Elegir captura')).toBeInTheDocument()
  })

  it('sin imagen de QR muestra el marcador y la alternativa del número', async () => {
    renderizar({ urlQr: null })
    expect(await screen.findByText('Aquí irá el código QR')).toBeInTheDocument()
    expect(screen.getByText('Mientras tanto, yapea al número')).toBeInTheDocument()
    expect(screen.queryByRole('img', { name: /Código QR para yapear/ })).toBeNull()
    expect(screen.queryByRole('link', { name: 'Guardar QR' })).toBeNull()
  })

  it('con imagen de QR la muestra con su texto alternativo y ofrece guardarla', async () => {
    renderizar({ urlQr: '/assets/qr-abc123.png' })
    const imagen = await screen.findByRole('img', {
      name: 'Código QR para yapear a Academia de ejemplo',
    })
    expect(imagen).toHaveAttribute('src', '/assets/qr-abc123.png')
    expect(screen.queryByText('Aquí irá el código QR')).toBeNull()
    const guardar = screen.getByRole('link', { name: 'Guardar QR' })
    expect(guardar).toHaveAttribute('href', '/assets/qr-abc123.png')
    expect(guardar).toHaveAttribute('download')
    expect(screen.getByText(/galería/)).toBeInTheDocument()
  })

  it('usa el logo de la academia si existe y, si no, el de reemplazo', async () => {
    const { unmount } = renderizar({ urlLogo: null })
    expect(await screen.findByRole('img', { name: 'Yape' })).toBeInTheDocument()
    unmount()
    renderizar({ urlLogo: '/assets/logo-yape.svg' })
    const logo = await screen.findByRole('img', { name: 'Yape' })
    expect(logo).toHaveAttribute('src', '/assets/logo-yape.svg')
  })

  it('no muestra datos bancarios aunque existan', async () => {
    vi.spyOn(inscripcionesApi, 'obtenerDatosPagoManual').mockResolvedValue({
      ...DATOS,
      banco: 'Banco de ejemplo',
      cuenta: '111-222',
      cci: '00000000000000000000',
    })
    vi.spyOn(inscripcionesApi, 'obtenerSitio').mockResolvedValue(SITIO)
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    render(
      <QueryClientProvider client={queryClient}>
        <TarjetaYape inscripcion={INSCRIPCION} urlQr={null} urlLogo={null} />
      </QueryClientProvider>,
    )
    await screen.findByText('999 888 777')
    expect(screen.queryByText(/111-222|Banco de ejemplo|CCI/)).toBeNull()
  })

  it('avisa que la academia revisa el pago en un plazo de 48 horas', async () => {
    renderizar()
    expect(
      await screen.findByText(
        'La academia revisará tu pago en un plazo máximo de 48 horas. Si el pago no se verifica correctamente, la separación de tu cupo puede ser modificada.',
      ),
    ).toBeInTheDocument()
  })

  it('no ofrece enviar el voucher: para escribir está el botón flotante', async () => {
    renderizar()
    await screen.findByText('999 888 777')
    expect(screen.queryByRole('link', { name: /WhatsApp/ })).toBeNull()
  })

  it('avisa que el cupo se confirma solo con el pago verificado', async () => {
    renderizar()
    expect(await screen.findByText('Tu inscripción fue registrada')).toBeInTheDocument()
    expect(
      screen.getByText(/cupo quedará confirmado únicamente cuando verifiquemos/),
    ).toBeInTheDocument()
  })

  it('sin captura subida no muestra el grupo de WhatsApp', async () => {
    renderizar()
    await screen.findByText('999 888 777')
    expect(screen.queryByRole('heading', { name: 'Únete al grupo de WhatsApp' })).toBeNull()
    expect(screen.queryByRole('link', { name: 'Unirme al grupo' })).toBeNull()
  })

  it('muestra el grupo de WhatsApp recién cuando el servidor confirma la captura', async () => {
    const subir = vi
      .spyOn(inscripcionesApi, 'subirCaptura')
      .mockRejectedValueOnce(new Error('sin conexión'))
      .mockResolvedValueOnce(CON_CAPTURA)
    renderizar()

    fireEvent.change(await screen.findByLabelText('Elegir captura'), {
      target: { files: [new File(['imagen'], 'yape.jpg', { type: 'image/jpeg' })] },
    })
    expect(screen.queryByRole('link', { name: 'Unirme al grupo' })).toBeNull()

    fireEvent.click(screen.getByRole('button', { name: 'Enviar captura' }))
    await screen.findByRole('alert')
    expect(screen.queryByRole('link', { name: 'Unirme al grupo' })).toBeNull()

    fireEvent.click(screen.getByRole('button', { name: 'Enviar captura' }))
    expect(await screen.findByRole('link', { name: 'Unirme al grupo' })).toBeInTheDocument()
    expect(subir).toHaveBeenCalledTimes(2)
  })

  it('con una captura ya subida invita al grupo de WhatsApp con el QR y el enlace', async () => {
    renderizar({ inscripcion: CON_CAPTURA })
    expect(
      await screen.findByRole('heading', { name: 'Únete al grupo de WhatsApp' }),
    ).toBeInTheDocument()
    expect(
      screen.getByRole('img', { name: /Código QR para unirse al grupo de WhatsApp/ }),
    ).toBeInTheDocument()
    const enlace = screen.getByRole('link', { name: 'Unirme al grupo' })
    expect(enlace).toHaveAttribute('href', ENLACE_GRUPO_WHATSAPP)
    expect(enlace).toHaveAttribute('target', '_blank')
    expect(enlace).toHaveAttribute('rel', 'noopener noreferrer')
  })
})
