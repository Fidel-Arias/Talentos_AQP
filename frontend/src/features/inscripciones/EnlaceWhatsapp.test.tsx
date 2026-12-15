import { render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ErrorApi } from '../../api/client'
import { inscripcionesApi } from './api'
import EnlaceWhatsapp from './EnlaceWhatsapp'
import type { Sitio } from './tipos'

const SITIO: Sitio = { whatsapp: '51900000000', pago_en_linea: true, pago_manual: true }

function renderizar(props: { etiqueta?: string; className?: string } = {}) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={queryClient}>
      <EnlaceWhatsapp mensaje="Hola, código INS-0007" {...props} />
    </QueryClientProvider>,
  )
}

describe('EnlaceWhatsapp', () => {
  afterEach(() => vi.restoreAllMocks())

  it('con número muestra un enlace con texto, seguro y que abre en otra pestaña', async () => {
    vi.spyOn(inscripcionesApi, 'obtenerSitio').mockResolvedValue(SITIO)
    renderizar()

    const enlace = await screen.findByRole('link', { name: 'Escribir por WhatsApp' })
    expect(enlace).toHaveAttribute(
      'href',
      'https://wa.me/51900000000?text=Hola%2C%20c%C3%B3digo%20INS-0007',
    )
    expect(enlace).toHaveAttribute('target', '_blank')
    expect(enlace).toHaveAttribute('rel', 'noopener noreferrer')
    expect(enlace).toHaveClass('boton')
  })

  it('admite otra etiqueta y otra clase', async () => {
    vi.spyOn(inscripcionesApi, 'obtenerSitio').mockResolvedValue(SITIO)
    renderizar({ etiqueta: 'Enviar voucher por WhatsApp', className: 'enlace-pie' })

    const enlace = await screen.findByRole('link', { name: 'Enviar voucher por WhatsApp' })
    expect(enlace).toHaveClass('enlace-pie')
    expect(enlace).not.toHaveClass('boton')
  })

  it('sin número no muestra nada', async () => {
    const pedir = vi
      .spyOn(inscripcionesApi, 'obtenerSitio')
      .mockResolvedValue({ ...SITIO, whatsapp: null })
    const { container } = renderizar()
    await vi.waitFor(() => expect(pedir).toHaveBeenCalled())
    await new Promise((r) => setTimeout(r, 20))
    expect(container).toBeEmptyDOMElement()
  })

  it('mientras carga no muestra nada', () => {
    vi.spyOn(inscripcionesApi, 'obtenerSitio').mockReturnValue(new Promise(() => {}))
    const { container } = renderizar()
    expect(container).toBeEmptyDOMElement()
  })

  it('si falla no muestra nada', async () => {
    const pedir = vi
      .spyOn(inscripcionesApi, 'obtenerSitio')
      .mockRejectedValue(new ErrorApi(500, { codigo: 'X', mensaje: 'x' }))
    const { container } = renderizar()
    await vi.waitFor(() => expect(pedir).toHaveBeenCalled())
    await new Promise((r) => setTimeout(r, 20))
    expect(container).toBeEmptyDOMElement()
  })
})
