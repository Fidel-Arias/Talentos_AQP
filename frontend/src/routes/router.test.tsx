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
      vi.fn().mockResolvedValue(new Response(JSON.stringify({ estado: 'ok' }))),
    )
    renderRuta('/')
    expect(await screen.findByText('API conectada')).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Talentos AQP')
  })

  it('muestra la página de no encontrado', () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('sin red')))
    renderRuta('/no-existe')
    expect(screen.getByText('Página no encontrada')).toBeInTheDocument()
  })
})
