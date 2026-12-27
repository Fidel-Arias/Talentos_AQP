import { fireEvent, render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ErrorApi } from '../../api/client'
import { inscripcionesApi } from './api'
import MisInscripcionesPage from './MisInscripcionesPage'
import type { EstadoInscripcion, Inscripcion } from './tipos'

// "Ya pagué: actualizar estado": respaldo del webhook en Mis inscripciones.

function inscripcion(estado: EstadoInscripcion, id = 7): Inscripcion {
  return {
    id,
    codigo: `INS-${String(id).padStart(4, '0')}`,
    periodo: '2027',
    alumno: { nombres: 'Ana', apellidos: 'Pérez', dni_enmascarado: '7•••••12' },
    sede: 'Don Bosco',
    categoria: 'Señoritas 13–17',
    hora_inicio: '08:00',
    hora_fin: '09:30',
    plan: 'mensual',
    estado,
    nivel: null,
    dias: null,
    monto_matricula_centimos: 3500,
    monto_plan_centimos: 17500,
    monto_uniforme_centimos: 0,
    talla_uniforme: null,
    monto_total_centimos: 21000,
    fecha_inicio: '2027-03-01',
    reserva_expira_en: new Date(Date.now() + 20 * 60_000).toISOString(),
    motivo_anulacion: null,
    capturas: [],
  }
}

function renderizar() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <MisInscripcionesPage />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

const PAGO_MANUAL = {
  titular: null,
  yape: '900000000',
  banco: null,
  cuenta: null,
  cci: null,
  pago_en_linea: true,
}

const BOTON = { name: 'Ya pagué: actualizar estado' }

afterEach(() => vi.restoreAllMocks())

describe('Mis inscripciones: Ya pagué', () => {
  it('lo ofrece con pendiente_pago y con vencida, no con una inscripción pagada', async () => {
    vi.spyOn(inscripcionesApi, 'obtenerDatosPagoManual').mockResolvedValue(PAGO_MANUAL)
    vi.spyOn(inscripcionesApi, 'listarInscripciones').mockResolvedValue([
      inscripcion('pendiente_pago', 1),
      inscripcion('vencida', 2),
      inscripcion('pendiente_examen', 3),
      inscripcion('anulada', 4),
    ])
    renderizar()
    expect(await screen.findAllByRole('button', BOTON)).toHaveLength(2)
  })

  it('no lo ofrece si no hay pago en línea', async () => {
    vi.spyOn(inscripcionesApi, 'obtenerDatosPagoManual').mockResolvedValue({
      ...PAGO_MANUAL,
      pago_en_linea: false,
    })
    vi.spyOn(inscripcionesApi, 'listarInscripciones').mockResolvedValue([
      inscripcion('pendiente_pago'),
    ])
    renderizar()
    await screen.findByText('900 000 000')
    expect(screen.queryByRole('button', BOTON)).toBeNull()
  })

  it('no lo ofrece mientras no se sabe si hay pago en línea', async () => {
    vi.spyOn(inscripcionesApi, 'obtenerDatosPagoManual').mockReturnValue(new Promise(() => {}))
    vi.spyOn(inscripcionesApi, 'listarInscripciones').mockResolvedValue([
      inscripcion('pendiente_pago'),
    ])
    renderizar()
    await screen.findByText(/Falta pagar/)
    expect(screen.queryByRole('button', BOTON)).toBeNull()
    expect(screen.getByText('Cargando cómo pagar…')).toBeInTheDocument()
  })

  it('no lo ofrece si los datos de pago no cargaron', async () => {
    vi.spyOn(inscripcionesApi, 'obtenerDatosPagoManual').mockRejectedValue(
      new ErrorApi(500, { codigo: 'X', mensaje: 'x' }),
    )
    vi.spyOn(inscripcionesApi, 'listarInscripciones').mockResolvedValue([
      inscripcion('pendiente_pago'),
    ])
    renderizar()
    await screen.findByText(/No pudimos cargar cómo pagar/)
    expect(screen.queryByRole('button', BOTON)).toBeNull()
  })

  it('consulta, muestra "Consultando…" y avisa si todavía no hay pago', async () => {
    vi.spyOn(inscripcionesApi, 'obtenerDatosPagoManual').mockResolvedValue(PAGO_MANUAL)
    vi.spyOn(inscripcionesApi, 'listarInscripciones').mockResolvedValue([
      inscripcion('pendiente_pago'),
    ])
    let responder!: (i: Inscripcion) => void
    const verificar = vi
      .spyOn(inscripcionesApi, 'verificarPago')
      .mockReturnValue(new Promise((r) => (responder = r)))
    renderizar()

    fireEvent.click(await screen.findByRole('button', BOTON))

    await vi.waitFor(() => expect(verificar).toHaveBeenCalledWith(7))
    expect(await screen.findByRole('button', { name: 'Consultando…' })).toBeDisabled()
    responder(inscripcion('pendiente_pago'))
    expect(await screen.findByText(/Todavía no vemos tu pago en Mercado Pago/)).toBeVisible()
    expect(screen.getByRole('button', BOTON)).toBeEnabled()
  })

  it('si el pago ya está confirmado, actualiza la tarjeta', async () => {
    vi.spyOn(inscripcionesApi, 'obtenerDatosPagoManual').mockResolvedValue(PAGO_MANUAL)
    vi.spyOn(inscripcionesApi, 'listarInscripciones').mockResolvedValue([
      inscripcion('pendiente_pago'),
    ])
    vi.spyOn(inscripcionesApi, 'verificarPago').mockResolvedValue(inscripcion('pendiente_examen'))
    renderizar()

    fireEvent.click(await screen.findByRole('button', BOTON))

    await vi.waitFor(() => expect(screen.queryByRole('button', BOTON)).toBeNull())
    expect(screen.getByText(/Pagado · Examen/)).toBeVisible()
    expect(screen.queryByText(/Todavía no vemos/)).toBeNull()
  })

  it('muestra el error si la consulta falla', async () => {
    vi.spyOn(inscripcionesApi, 'obtenerDatosPagoManual').mockResolvedValue(PAGO_MANUAL)
    vi.spyOn(inscripcionesApi, 'listarInscripciones').mockResolvedValue([
      inscripcion('pendiente_pago'),
    ])
    vi.spyOn(inscripcionesApi, 'verificarPago').mockRejectedValue(
      new ErrorApi(502, { codigo: 'ERROR_PASARELA', mensaje: 'Mercado Pago no respondió.' }),
    )
    renderizar()

    fireEvent.click(await screen.findByRole('button', BOTON))

    expect(await screen.findByRole('alert')).toHaveTextContent('Mercado Pago no respondió.')
    expect(screen.getByRole('button', BOTON)).toBeEnabled()
  })
})
