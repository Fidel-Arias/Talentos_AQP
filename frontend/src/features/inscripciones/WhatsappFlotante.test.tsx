import { render, screen, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { inscripcionesApi } from './api'
import WhatsappFlotante from './WhatsappFlotante'

function renderizar(whatsapp: string | null, conMouse: boolean) {
  vi.stubGlobal('matchMedia', () => ({ matches: conMouse }))
  const sitio = vi
    .spyOn(inscripcionesApi, 'obtenerSitio')
    .mockResolvedValue({ whatsapp, pago_en_linea: false, pago_manual: true })
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={queryClient}>
      <WhatsappFlotante />
    </QueryClientProvider>,
  )
  return sitio
}

async function destino() {
  const enlace = await screen.findByRole('link', { name: /Chatear por WhatsApp/ })
  expect(enlace).toHaveAttribute('target', '_blank')
  return new URL(enlace.getAttribute('href')!)
}

describe('WhatsappFlotante', () => {
  afterEach(() => {
    vi.restoreAllMocks()
    vi.unstubAllGlobals()
  })

  it('en computadora abre WhatsApp Web con el número y un mensaje', async () => {
    renderizar('51999888777', true)
    const url = await destino()
    expect(url.origin + url.pathname).toBe('https://web.whatsapp.com/send')
    expect(url.searchParams.get('phone')).toBe('51999888777')
    expect(url.searchParams.get('text')).toMatch(/Talentos AQP/)
  })

  it('en celular abre la aplicación', async () => {
    renderizar('51999888777', false)
    const url = await destino()
    expect(url.origin + url.pathname).toBe('https://wa.me/51999888777')
  })

  it('sin número configurado no se muestra', async () => {
    const sitio = renderizar(null, true)
    await waitFor(() => expect(sitio).toHaveBeenCalled())
    expect(screen.queryByRole('link')).toBeNull()
  })
})
