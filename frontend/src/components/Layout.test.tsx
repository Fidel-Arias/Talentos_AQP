import { render, screen, within } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { inscripcionesApi } from '../features/inscripciones/api'
import type { Sitio } from '../features/inscripciones/tipos'
import { SesionContext, type ContextoSesion } from '../features/auth/sesion'
import Layout from './Layout'

const SESION: ContextoSesion = {
  usuario: null,
  cargando: false,
  iniciarSesion: vi.fn(),
  registrar: vi.fn(),
  cerrarSesion: async () => {},
}

const SITIO: Sitio = { whatsapp: '51900000000', pago_en_linea: true, pago_manual: true }

function renderizar(ruta = '/') {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  // Router de datos, como en la app: el Layout usa ScrollRestoration.
  const router = createMemoryRouter([{ path: '*', element: <Layout /> }], {
    initialEntries: [ruta],
  })
  return render(
    <QueryClientProvider client={queryClient}>
      <SesionContext value={SESION}>
        <RouterProvider router={router} />
      </SesionContext>
    </QueryClientProvider>,
  )
}

describe('Layout: pie de página', () => {
  afterEach(() => vi.restoreAllMocks())

  it('con número de WhatsApp muestra "Contacto" con el enlace y un mensaje genérico', async () => {
    vi.spyOn(inscripcionesApi, 'obtenerSitio').mockResolvedValue(SITIO)
    renderizar()

    const pie = screen.getByRole('contentinfo')
    const enlace = await within(pie).findByRole('link', { name: 'Escribir por WhatsApp' })
    expect(within(pie).getByRole('heading', { name: 'Contacto' })).toBeInTheDocument()
    expect(enlace).toHaveAttribute('target', '_blank')
    expect(enlace).toHaveAttribute('rel', 'noopener noreferrer')
    const url = new URL(enlace.getAttribute('href')!)
    expect(url.origin + url.pathname).toBe('https://wa.me/51900000000')
    expect(url.searchParams.get('text')).toMatch(/^Hola/)
  })

  it('la descripción no anuncia varones mientras su franja no se ofrece', () => {
    vi.spyOn(inscripcionesApi, 'obtenerSitio').mockReturnValue(new Promise(() => {}))
    renderizar()
    const pie = screen.getByRole('contentinfo')
    expect(within(pie).getByText(/Academia de vóley para niños y señoritas/)).toBeInTheDocument()
    expect(within(pie).queryByText(/varones/i)).toBeNull()
  })

  it('sin número no muestra la columna "Contacto"', async () => {
    const pedir = vi
      .spyOn(inscripcionesApi, 'obtenerSitio')
      .mockResolvedValue({ ...SITIO, whatsapp: null })
    renderizar()

    await vi.waitFor(() => expect(pedir).toHaveBeenCalled())
    await new Promise((r) => setTimeout(r, 20))
    expect(screen.queryByRole('heading', { name: 'Contacto' })).toBeNull()
    expect(screen.getByRole('heading', { name: 'Sedes' })).toBeInTheDocument()
  })

  it('mientras carga no muestra "Contacto"', () => {
    vi.spyOn(inscripcionesApi, 'obtenerSitio').mockReturnValue(new Promise(() => {}))
    renderizar()
    expect(screen.queryByRole('heading', { name: 'Contacto' })).toBeNull()
  })
})

describe('Layout: WhatsApp flotante', () => {
  afterEach(() => vi.restoreAllMocks())

  it('aparece en las páginas de las familias', async () => {
    vi.spyOn(inscripcionesApi, 'obtenerSitio').mockResolvedValue(SITIO)
    renderizar('/mis-inscripciones')
    expect(await screen.findByRole('link', { name: /Chatear por WhatsApp/ })).toBeInTheDocument()
  })

  it('no aparece en el panel administrativo', async () => {
    vi.spyOn(inscripcionesApi, 'obtenerSitio').mockResolvedValue(SITIO)
    renderizar('/admin')
    await screen.findByRole('link', { name: 'Escribir por WhatsApp' })
    expect(screen.queryByRole('link', { name: /Chatear por WhatsApp/ })).toBeNull()
  })
})
