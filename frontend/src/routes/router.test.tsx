import { render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { rutas } from './router'

function renderRuta(ruta: string) {
  const router = createMemoryRouter(rutas, { initialEntries: [ruta] })
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  )
}

describe('rutas', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('muestra la oferta en la página de inicio', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn((url: string) =>
        Promise.resolve(
          url.endsWith('/health')
            ? new Response(JSON.stringify({ estado: 'ok' }))
            : new Response(JSON.stringify({ codigo: 'NO_AUTENTICADO', mensaje: '' }), {
                status: 401,
              }),
        ),
      ),
    )
    renderRuta('/')
    expect(await screen.findByRole('heading', { level: 1 })).toHaveTextContent('Talentos AQP')
    // El estado técnico de la API no se muestra a las familias
    expect(screen.queryByText(/API conectada/)).not.toBeInTheDocument()
  })

  it('pide iniciar sesión para matricular', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('sin red')))
    renderRuta('/matricula')
    expect(await screen.findByRole('heading', { name: 'Iniciar sesión' })).toBeInTheDocument()
  })

  it('muestra la página de no encontrado', () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('sin red')))
    renderRuta('/no-existe')
    expect(screen.getByText('Página no encontrada')).toBeInTheDocument()
  })
})
