import { fireEvent, render, screen, within } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { inscripcionesApi } from './api'
import type { Sitio } from './tipos'
import { ofertaSimulada } from './mocks/oferta'
import OfertaPage from './OfertaPage'

function renderizar() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <OfertaPage />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

/**
 * Espera a que cargue la oferta con una consulta barata. `findByRole` calcula el árbol de
 * accesibilidad en cada intento (jsdom: unos 130 ms la primera vez, ~500 ms con la máquina
 * cargada) y ese costo se come el segundo de espera de Testing Library, junto con la carga
 * misma de los datos (unos 450 ms con la máquina cargada). Así fallaba, rara vez, el primer test.
 */
const esperarOferta = () => screen.findByText('Horarios y cupos')

describe('OfertaPage', () => {
  afterEach(() => vi.restoreAllMocks())

  it('muestra las franjas de la sede elegida con sus cupos', async () => {
    renderizar()
    await esperarOferta()
    // Don Bosco (primera sede). Los cupos se muestran por grupo de días: la franja de
    // 12 cupos de la simulación tiene 6 en Lun-Mié-Vie y 6 en Mar-Jue-Sáb.
    expect(screen.getByRole('button', { name: 'Don Bosco' })).toHaveAttribute(
      'aria-pressed',
      'true',
    )
    expect(screen.getAllByText('6 cupos libres')).toHaveLength(2)
    expect(screen.getAllByText('Lun-Mié-Vie:').length).toBeGreaterThan(0)
    expect(screen.getAllByText('Mar-Jue-Sáb:').length).toBeGreaterThan(0)
    expect(screen.getAllByText('Sin cupos').length).toBeGreaterThan(0)

    fireEvent.click(screen.getByRole('button', { name: 'Cayma' }))
    expect(screen.getByText('Últimos 2 cupos')).toBeInTheDocument()
    expect(screen.getByText('Último cupo')).toBeInTheDocument()
    expect(screen.queryByText('6 cupos libres')).not.toBeInTheDocument()
  })

  it('la presentación sigue igual', async () => {
    renderizar()
    await esperarOferta()
    expect(screen.getByText(/niños de 6 a 12 años y señoritas de 12 a 17/)).toBeInTheDocument()
  })

  it('la noche dice quiénes entran en la categoría mixta (VG-38)', async () => {
    renderizar()
    await esperarOferta()
    expect(screen.getByText('Noche')).toBeInTheDocument()
    expect(screen.getByText('Varones (todas las edades) y damas desde 18 años')).toBeInTheDocument()
    // Solo la mixta con edad mínima para mujeres lleva ese texto.
    expect(screen.getAllByText(/damas desde/)).toHaveLength(1)
  })

  it('el texto de la categoría mixta sale de sus datos', async () => {
    const oferta = ofertaSimulada()
    oferta.categorias = oferta.categorias.map((c) =>
      c.edad_min_femenino === null ? c : { ...c, edad_min: 10, edad_min_femenino: 21 },
    )
    vi.spyOn(inscripcionesApi, 'obtenerOferta').mockResolvedValue(oferta)
    renderizar()
    await esperarOferta()
    expect(screen.getByText('Varones (desde 10 años) y damas desde 21 años')).toBeInTheDocument()
  })

  it('muestra la tarde solo en Don Bosco (niños de 6 a 11 años)', async () => {
    renderizar()
    const tarde = await screen.findByRole('link', { name: /Inscribir en Niños 6–11/ })
    expect(tarde).toHaveAttribute('href', '/matricula?franja=7')
    expect(screen.getByText('Tarde')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Cayma' }))
    expect(screen.queryByText('Tarde')).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /Niños 6–11/ })).not.toBeInTheDocument()
  })

  it('enlaza "Inscribir" al formulario con la franja, salvo si no hay cupos', async () => {
    renderizar()
    const inscribir = await screen.findByRole('link', { name: /Inscribir en Señoritas 13–17/ })
    expect(inscribir).toHaveAttribute('href', '/matricula?franja=1')
    expect(screen.queryByRole('link', { name: /Inscribir en Niños 6–9/ })).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Matricular' })).toHaveAttribute('href', '/matricula')
  })

  it('muestra niveles con sus días, precios vigentes y el aviso de no devoluciones', async () => {
    renderizar()
    const precios = await screen.findByRole('table')
    expect(within(precios).getByText('S/ 35.00')).toBeInTheDocument()
    expect(within(precios).getByText('S/ 175.00')).toBeInTheDocument()
    // Los planes sin precio no se publican
    expect(within(precios).queryByText(/Plan semestral|Plan anual/)).not.toBeInTheDocument()
    expect(screen.getByText('Avanzado').parentElement).toHaveTextContent(
      'Lunes, miércoles y viernes',
    )
    expect(screen.getByRole('note')).toHaveTextContent('No hay devoluciones')
  })

  it('destaca como nota importante la elección de nivel y el examen del primer día', async () => {
    renderizar()
    await esperarOferta()
    const nota = screen.getByRole('complementary', { name: /Importante/ })
    expect(nota).toHaveTextContent('eliges el nivel')
    expect(nota).toHaveTextContent('primer día de clases (lun 4 ene 2027)')
    expect(nota).toHaveTextContent('examen de rendimiento')
  })

  it('oculta los botones de inscripción si las inscripciones están cerradas', async () => {
    const oferta = ofertaSimulada()
    oferta.periodo.inscripciones_abiertas = false
    vi.spyOn(inscripcionesApi, 'obtenerOferta').mockResolvedValue(oferta)
    renderizar()
    expect(await screen.findByText(/aún no están abiertas/)).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /Inscribir|Matricular/ })).not.toBeInTheDocument()
  })

  it('permite reintentar si la oferta no carga', async () => {
    const espia = vi
      .spyOn(inscripcionesApi, 'obtenerOferta')
      .mockRejectedValueOnce(new Error('sin red'))
    renderizar()
    fireEvent.click(await screen.findByRole('button', { name: 'Reintentar' }))
    expect(await screen.findByText('12 cupos libres')).toBeInTheDocument()
    expect(espia).toHaveBeenCalledTimes(2)
  })
})

describe('OfertaPage: formas de pago anunciadas', () => {
  afterEach(() => vi.restoreAllMocks())

  const sitio = (parcial: Partial<Sitio>) =>
    vi
      .spyOn(inscripcionesApi, 'obtenerSitio')
      .mockResolvedValue({ whatsapp: null, pago_en_linea: false, pago_manual: false, ...parcial })

  it('con pago en línea mantiene "Paga con Yape o tarjeta"', async () => {
    sitio({ pago_en_linea: true, pago_manual: true })
    renderizar()
    expect(await screen.findByText('Paga con Yape o tarjeta')).toBeInTheDocument()
  })

  it('con pago en línea y sin pago manual también', async () => {
    sitio({ pago_en_linea: true })
    renderizar()
    expect(await screen.findByText('Paga con Yape o tarjeta')).toBeInTheDocument()
  })

  it('solo con pago manual dice "Paga con Yape"', async () => {
    sitio({ pago_manual: true })
    renderizar()
    expect(await screen.findByText('Paga con Yape')).toBeInTheDocument()
    expect(screen.queryByText(/tarjeta|transferencia/)).toBeNull()
  })

  it('sin ninguna forma de pago omite el ítem', async () => {
    const pedir = sitio({})
    renderizar()
    await vi.waitFor(() => expect(pedir).toHaveBeenCalled())
    await esperarOferta()
    expect(screen.queryByText(/^Paga con/)).toBeNull()
    expect(screen.getByText(/^Matrícula S\/ /)).toBeInTheDocument()
  })

  it('mientras carga omite el ítem, sin afirmar nada', () => {
    vi.spyOn(inscripcionesApi, 'obtenerSitio').mockReturnValue(new Promise(() => {}))
    renderizar()
    expect(screen.queryByText(/^Paga con/)).toBeNull()
  })

  it('si falla omite el ítem', async () => {
    vi.spyOn(inscripcionesApi, 'obtenerSitio').mockRejectedValue(new Error('x'))
    renderizar()
    await esperarOferta()
    await new Promise((r) => setTimeout(r, 20))
    expect(screen.queryByText(/^Paga con/)).toBeNull()
  })
})
