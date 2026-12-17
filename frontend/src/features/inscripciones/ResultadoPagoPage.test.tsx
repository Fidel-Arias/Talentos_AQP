import { act, fireEvent, render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter, Route, Routes } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ErrorApi } from '../../api/client'
import { inscripcionesApi } from './api'
import { apiSimulada, reiniciarSimulacion } from './mocks/api'
import { BotonPagar } from './InscripcionPage'
import ResultadoPagoPage from './ResultadoPagoPage'
import type { EstadoInscripcion, Inscripcion, Sitio } from './tipos'

// VG-9: página de retorno de Mercado Pago. El resultado de la URL nunca prueba el pago:
// el estado que se muestra sale de la inscripción en el backend (la confirmación llega por webhook).

function inscripcion(estado: EstadoInscripcion, minutosReserva = 20): Inscripcion {
  return {
    id: 7,
    codigo: 'INS-0007',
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
    reserva_expira_en: new Date(Date.now() + minutosReserva * 60_000).toISOString(),
    motivo_anulacion: null,
    capturas: [],
  }
}

function renderizar(ruta: string) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[ruta]}>
        <Routes>
          <Route path="/pago/:resultado" element={<ResultadoPagoPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

const lista = (...i: Inscripcion[]) =>
  vi.spyOn(inscripcionesApi, 'listarInscripciones').mockResolvedValue(i)

// Por defecto la verificación contra Mercado Pago falla: la página no debe depender de ella.
let verificar: ReturnType<typeof vi.spyOn>

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: true })
  verificar = vi
    .spyOn(inscripcionesApi, 'verificarPago')
    .mockRejectedValue(new ErrorApi(502, { codigo: 'ERROR_PASARELA', mensaje: 'Falla' }))
})

afterEach(() => {
  vi.useRealTimers()
  vi.restoreAllMocks()
})

// Espera a que salga el "Cargando…" y devuelve el aviso de estado de la página.
const estadoVisible = async () => {
  await vi.waitFor(() => expect(screen.queryByText('Cargando…')).toBeNull())
  return screen.getByRole('status')
}

const avanzar = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms))

describe('Resultado del pago: espera de la confirmación', () => {
  it('no da el pago por hecho mientras la inscripción sigue pendiente_pago', async () => {
    lista(inscripcion('pendiente_pago'))
    renderizar('/pago/exito?external_reference=7')

    expect(await estadoVisible()).toHaveTextContent(/confirmando tu pago/i)
    expect(screen.queryByRole('button', { name: /Descargar comprobante/ })).toBeNull()
    expect(screen.queryByRole('button', { name: /Pagar/ })).toBeNull()
  })

  it('consulta cada 3 s y confirma cuando pasa a pendiente_examen', async () => {
    const listar = vi
      .spyOn(inscripcionesApi, 'listarInscripciones')
      .mockResolvedValueOnce([inscripcion('pendiente_pago')])
      .mockResolvedValue([inscripcion('pendiente_examen')])
    renderizar('/pago/pendiente?external_reference=7')
    await screen.findByText(/confirmando tu pago/i)
    expect(listar).toHaveBeenCalledTimes(1)

    await avanzar(3100)

    const estado = await estadoVisible()
    expect(estado).toHaveTextContent('Pago confirmado')
    expect(estado).toHaveTextContent('Ana Pérez')
    expect(estado).toHaveTextContent('Don Bosco')
    expect(estado).toHaveTextContent('08:00–09:30')
    expect(estado).toHaveTextContent(/Examen.*1 mar 2027/)
    expect(screen.getByRole('button', { name: 'Descargar comprobante' })).toBeEnabled()
  })

  it('deja de consultar a los 60 s y avisa que no debe pagar otra vez', async () => {
    const listar = lista(inscripcion('pendiente_pago', 120))
    renderizar('/pago/exito?external_reference=7')
    await screen.findByText(/confirmando tu pago/i)

    await avanzar(61_000)

    const estado = await estadoVisible()
    expect(estado).toHaveTextContent(/más de lo normal/i)
    expect(estado).toHaveTextContent(/Mis inscripciones/)
    expect(estado).toHaveTextContent(/no vuelvas a pagar/i)
    expect(screen.queryByRole('button', { name: /Pagar/ })).toBeNull()

    const llamadas = listar.mock.calls.length
    expect(llamadas).toBeLessThanOrEqual(23)
    await avanzar(30_000)
    expect(listar).toHaveBeenCalledTimes(llamadas)
  })

  it('limpia la consulta al salir de la página', async () => {
    const listar = lista(inscripcion('pendiente_pago'))
    const { unmount } = renderizar('/pago/exito?external_reference=7')
    await screen.findByText(/confirmando tu pago/i)
    unmount()
    const llamadas = listar.mock.calls.length

    await avanzar(70_000)

    expect(listar).toHaveBeenCalledTimes(llamadas)
  })

  it('con la reserva vencida sigue esperando: el webhook aún puede confirmar el pago', async () => {
    lista(inscripcion('vencida', -5))
    renderizar('/pago/exito?external_reference=7')

    const estado = await estadoVisible()
    expect(estado).toHaveTextContent(/confirmando tu pago/i)
    expect(estado).not.toHaveTextContent(/comunícate/i)
    expect(screen.queryByRole('button', { name: /Pagar/ })).toBeNull()
    expect(screen.queryByRole('link', { name: /inscribir/i })).toBeNull()
  })

  it('pasa de vencida a confirmada si el webhook llega tarde', async () => {
    vi.spyOn(inscripcionesApi, 'listarInscripciones')
      .mockResolvedValueOnce([inscripcion('vencida', -5)])
      .mockResolvedValue([inscripcion('pendiente_examen')])
    renderizar('/pago/exito?external_reference=7')
    await screen.findByText(/confirmando tu pago/i)

    await avanzar(3100)

    expect(await screen.findByText('Pago confirmado')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Descargar comprobante' })).toBeEnabled()
  })

  it('si sigue vencida a los 60 s manda a la academia y deja de consultar', async () => {
    const listar = lista(inscripcion('vencida', -5))
    renderizar('/pago/pendiente?external_reference=7')
    await screen.findByText(/confirmando tu pago/i)

    await avanzar(61_000)

    const estado = await estadoVisible()
    expect(estado).toHaveTextContent(/comunícate con la academia/i)
    expect(estado).toHaveTextContent(/no pagues otra vez/i)
    expect(screen.queryByRole('button', { name: /Pagar/ })).toBeNull()
    expect(screen.queryByRole('link', { name: /inscribir/i })).toBeNull()
    const llamadas = listar.mock.calls.length
    await avanzar(30_000)
    expect(listar).toHaveBeenCalledTimes(llamadas)
  })

  it('con pendiente_pago y reserva vencida a los 60 s tampoco invita a pagar', async () => {
    lista(inscripcion('pendiente_pago', -1))
    renderizar('/pago/pendiente?external_reference=7')
    await screen.findByText(/confirmando tu pago/i)

    await avanzar(61_000)

    expect(await estadoVisible()).toHaveTextContent(/comunícate con la academia/i)
    expect(screen.queryByRole('button', { name: /Pagar/ })).toBeNull()
  })
})

describe('Resultado del pago: verificación contra Mercado Pago (respaldo del webhook)', () => {
  it('verifica al llegar y luego cada 12 s, no cada 3 s', async () => {
    lista(inscripcion('pendiente_pago', 120))
    renderizar('/pago/exito?external_reference=7')
    await screen.findByText(/confirmando tu pago/i)
    await vi.waitFor(() => expect(verificar).toHaveBeenCalledTimes(1))
    expect(verificar).toHaveBeenCalledWith(7)

    await avanzar(6_000)
    expect(verificar).toHaveBeenCalledTimes(1)
    await avanzar(7_000)
    expect(verificar).toHaveBeenCalledTimes(2)
    await avanzar(12_000)
    expect(verificar).toHaveBeenCalledTimes(3)
  })

  it('con la verificación fallando la página sigue consultando la lista y confirma', async () => {
    vi.spyOn(inscripcionesApi, 'listarInscripciones')
      .mockResolvedValueOnce([inscripcion('pendiente_pago')])
      .mockResolvedValue([inscripcion('pendiente_examen')])
    renderizar('/pago/pendiente?external_reference=7')
    await screen.findByText(/confirmando tu pago/i)

    await avanzar(3100)

    expect(await screen.findByText('Pago confirmado')).toBeInTheDocument()
    expect(screen.queryByRole('alert')).toBeNull()
  })

  it('si la verificación confirma el pago, la página lo muestra y deja de verificar', async () => {
    lista(inscripcion('pendiente_pago', 120))
    verificar.mockResolvedValue(inscripcion('pendiente_examen'))
    renderizar('/pago/exito?external_reference=7')

    expect(await screen.findByText('Pago confirmado')).toBeInTheDocument()
    const llamadas = verificar.mock.calls.length
    await avanzar(40_000)
    expect(verificar).toHaveBeenCalledTimes(llamadas)
  })

  it('deja de verificar a los 60 s', async () => {
    lista(inscripcion('pendiente_pago', 120))
    renderizar('/pago/exito?external_reference=7')
    await screen.findByText(/confirmando tu pago/i)

    await avanzar(61_000)
    const llamadas = verificar.mock.calls.length
    expect(llamadas).toBeLessThanOrEqual(6)
    await avanzar(40_000)
    expect(verificar).toHaveBeenCalledTimes(llamadas)
  })

  it('verifica también una inscripción vencida (pago tardío)', async () => {
    lista(inscripcion('vencida', -5))
    renderizar('/pago/exito?external_reference=7')
    await vi.waitFor(() => expect(verificar).toHaveBeenCalledWith(7))
  })

  it('no verifica con el resultado error ni con la inscripción ya confirmada', async () => {
    lista(inscripcion('pendiente_pago'))
    const { unmount } = renderizar('/pago/error?external_reference=7')
    await screen.findByRole('button', { name: /Pagar/ })
    unmount()
    lista(inscripcion('pendiente_examen'))
    renderizar('/pago/exito?external_reference=7')
    await screen.findByText('Pago confirmado')
    await avanzar(15_000)
    expect(verificar).not.toHaveBeenCalled()
  })
})

describe('Resultado del pago: la inscripción manda sobre la URL', () => {
  it('muestra la matrícula confirmada aunque la URL diga error', async () => {
    lista(inscripcion('matriculada'))
    renderizar('/pago/error?external_reference=7')

    expect(await estadoVisible()).toHaveTextContent('Pago confirmado')
    expect(screen.queryByRole('button', { name: /Pagar/ })).toBeNull()
  })
})

describe('Resultado del pago: error', () => {
  it('con reserva vigente ofrece pagar de nuevo', async () => {
    lista(inscripcion('pendiente_pago'))
    renderizar('/pago/error?external_reference=7')

    expect(await screen.findByRole('button', { name: 'Pagar S/ 210.00' })).toBeEnabled()
    expect(screen.getByRole('status')).toHaveTextContent(/no se completó/i)
    expect(screen.queryByRole('button', { name: /Descargar comprobante/ })).toBeNull()
  })

  it('con reserva vencida ofrece inscribir de nuevo', async () => {
    lista(inscripcion('vencida', -5))
    renderizar('/pago/error?external_reference=7')

    const enlace = await screen.findByRole('link', { name: /inscribir/i })
    expect(enlace).toHaveAttribute('href', '/matricula')
    expect(screen.queryByRole('button', { name: /Pagar/ })).toBeNull()
  })

  it('con pendiente_pago y reserva vencida ofrece inscribir de nuevo', async () => {
    lista(inscripcion('pendiente_pago', -1))
    renderizar('/pago/error?external_reference=7')

    expect(await screen.findByRole('link', { name: /inscribir/i })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Pagar/ })).toBeNull()
  })
})

describe('Resultado del pago: sin inscripción', () => {
  it('sin external_reference no afirma que se pagó', async () => {
    lista(inscripcion('pendiente_examen'))
    renderizar('/pago/exito')

    expect(await screen.findByText(/No pudimos identificar tu inscripción/)).toBeInTheDocument()
    expect(screen.queryByText('Pago confirmado')).toBeNull()
    expect(screen.getByRole('link', { name: 'Ver mis inscripciones' })).toBeInTheDocument()
  })
})

describe('Botón de pago: errores de Mercado Pago', () => {
  const casos: [string, number, string][] = [
    [
      'PAGO_NO_DISPONIBLE',
      503,
      'El pago en línea no está disponible por ahora. Inténtalo más tarde.',
    ],
    ['ERROR_PASARELA', 502, 'Mercado Pago no respondió. No se te cobró nada; inténtalo de nuevo.'],
  ]
  it.each(casos)('muestra el mensaje de %s', async (codigo, status, mensaje) => {
    vi.spyOn(inscripcionesApi, 'iniciarPago').mockRejectedValue(
      new ErrorApi(status, { codigo, mensaje }),
    )
    render(
      <MemoryRouter>
        <QueryClientProvider client={new QueryClient()}>
          <BotonPagar inscripcion={inscripcion('pendiente_pago')} />
        </QueryClientProvider>
      </MemoryRouter>,
    )

    fireEvent.click(screen.getByRole('button', { name: 'Pagar S/ 210.00' }))

    expect(await screen.findByRole('alert')).toHaveTextContent(mensaje)
    expect(screen.getByRole('button', { name: 'Pagar S/ 210.00' })).toBeEnabled()
  })
})

describe('API simulada: contrato de POST /inscripciones/{id}/pagos', () => {
  it('rechaza con ESTADO_NO_PERMITE si la inscripción ya no está pendiente de pago', async () => {
    vi.useRealTimers()
    reiniciarSimulacion()
    const oferta = await apiSimulada.obtenerOferta()
    const franja = oferta.franjas.find((f) => f.cupos_libres > 0)!
    const categoria = oferta.categorias.find((c) => c.id === franja.categoria_id)!
    const anio = Number(oferta.periodo.fecha_corte_edad.slice(0, 4)) - categoria.edad_min
    const creada = await apiSimulada.crearInscripcion({
      alumno: {
        nombres: 'Ana',
        apellidos: 'Pérez',
        dni: '71234512',
        fecha_nacimiento: `${anio}-01-01`,
        sexo: categoria.sexo ?? 'F',
      },
      franja_id: franja.id,
      nivel_id: 3,
      plan: 'mensual',
      talla_uniforme: null,
      consentimiento: { parentesco: 'madre', declara_representacion: true, version: '2027-01' },
    })
    const { init_point } = await apiSimulada.iniciarPago(creada.id)
    expect(init_point).toBe(`/pago/exito?external_reference=${creada.id}`)

    await expect(apiSimulada.iniciarPago(creada.id)).rejects.toMatchObject({
      status: 409,
      codigo: 'ESTADO_NO_PERMITE',
    })
    reiniciarSimulacion()
  })
})

describe('Resultado del pago: sin pago en línea', () => {
  it('con reserva vigente no ofrece Pagar y muestra los datos manuales abiertos', async () => {
    vi.spyOn(inscripcionesApi, 'obtenerDatosPagoManual').mockResolvedValue({
      titular: null,
      yape: '900000000',
      banco: null,
      cuenta: null,
      cci: null,
      pago_en_linea: false,
    })
    lista(inscripcion('pendiente_pago'))
    renderizar('/pago/error?external_reference=7')

    expect(await screen.findByText('900 000 000')).toBeVisible()
    expect(screen.queryByRole('button', { name: /Pagar/ })).toBeNull()
  })
})

describe('Resultado del pago: contacto por WhatsApp', () => {
  const SITIO: Sitio = { whatsapp: '51900000000', pago_en_linea: true, pago_manual: true }
  const textoDe = (enlace: HTMLElement) =>
    new URL(enlace.getAttribute('href')!).searchParams.get('text')

  it('con la reserva vencida y sin pago visible ofrece escribir con el código', async () => {
    vi.spyOn(inscripcionesApi, 'obtenerSitio').mockResolvedValue(SITIO)
    lista(inscripcion('vencida', -5))
    renderizar('/pago/pendiente?external_reference=7')
    await screen.findByText(/confirmando tu pago/i)

    await avanzar(61_000)

    const estado = await estadoVisible()
    expect(estado).toHaveTextContent(/comunícate con la academia/i)
    const enlace = await screen.findByRole('link', { name: 'Escribir por WhatsApp' })
    expect(textoDe(enlace)).toContain('INS-0007')
    expect(textoDe(enlace)).not.toMatch(/Ana|Pérez/)
  })

  it('con la inscripción anulada ofrece escribir con el código', async () => {
    vi.spyOn(inscripcionesApi, 'obtenerSitio').mockResolvedValue(SITIO)
    lista(inscripcion('anulada'))
    renderizar('/pago/error?external_reference=7')

    expect(await screen.findByText(/fue anulada/)).toBeInTheDocument()
    const enlace = await screen.findByRole('link', { name: 'Escribir por WhatsApp' })
    expect(textoDe(enlace)).toContain('INS-0007')
  })

  it('con la reserva vencida y el error no dice "comunícate" y no ofrece el contacto', async () => {
    vi.spyOn(inscripcionesApi, 'obtenerSitio').mockResolvedValue(SITIO)
    lista(inscripcion('vencida', -5))
    renderizar('/pago/error?external_reference=7')

    await screen.findByText(/tu reserva venció/)
    await new Promise((r) => setTimeout(r, 20))
    expect(screen.queryByRole('link', { name: 'Escribir por WhatsApp' })).toBeNull()
  })

  it('sin número de WhatsApp los avisos quedan como antes', async () => {
    vi.spyOn(inscripcionesApi, 'obtenerSitio').mockResolvedValue({ ...SITIO, whatsapp: null })
    lista(inscripcion('anulada'))
    renderizar('/pago/error?external_reference=7')

    await screen.findByText(/fue anulada/)
    await new Promise((r) => setTimeout(r, 20))
    expect(screen.queryByRole('link', { name: 'Escribir por WhatsApp' })).toBeNull()
  })
})
