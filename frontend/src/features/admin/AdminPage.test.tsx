import { fireEvent, render, screen, within } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ErrorApi } from '../../api/client'
import { inscripcionesApi } from '../inscripciones/api'
import { ofertaSimulada } from '../inscripciones/mocks/oferta'
import AdminPage from './AdminPage'
import { adminApi } from './api'
import type {
  Cancha,
  FranjaAdmin,
  InscripcionAdmin,
  PagoAdmin,
  PaginaInscripciones,
  Tarifa,
} from './tipos'

// VG-11: panel admin mínimo (PC).

function inscripcion(cambios: Partial<InscripcionAdmin> = {}): InscripcionAdmin {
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
    estado: 'pendiente_pago',
    nivel: null,
    dias: null,
    monto_matricula_centimos: 3000,
    monto_plan_centimos: 17000,
    monto_uniforme_centimos: 0,
    talla_uniforme: null,
    monto_total_centimos: 20000,
    fecha_inicio: '2027-03-01',
    reserva_expira_en: new Date(Date.now() + 20 * 60_000).toISOString(),
    motivo_anulacion: null,
    capturas: [],
    franja_id: 1,
    horario_id: null,
    apoderado: { nombres: 'Rosa', apellidos: 'Quispe', correo: 'rosa@x.pe', telefono: '987654321' },
    pago: null,
    pagos_por_devolver: [],
    ...cambios,
  }
}

const pagina = (items: InscripcionAdmin[]): PaginaInscripciones => ({
  items,
  total: items.length,
  pagina: 1,
  por_pagina: 50,
})

const franjas: FranjaAdmin[] = [
  {
    id: 1,
    sede_id: 1,
    sede: 'Don Bosco',
    categoria_id: 1,
    categoria: 'Señoritas 13–17',
    hora_inicio: '08:00',
    hora_fin: '09:30',
    activa: true,
    horarios: [
      {
        id: 11,
        dias: { codigo: 'LMV', nombre: 'Lunes, miércoles y viernes' },
        activo: true,
        canchas: [1, 2],
        cupos: 30,
        ocupados: 4,
      },
      {
        id: 12,
        dias: { codigo: 'MJS', nombre: 'Martes, jueves y sábado' },
        activo: true,
        canchas: [1, 2],
        cupos: 30,
        ocupados: 0,
      },
    ],
  },
  {
    id: 4,
    sede_id: 2,
    sede: 'Cayma',
    categoria_id: 1,
    categoria: 'Señoritas 13–17',
    hora_inicio: '08:00',
    hora_fin: '09:30',
    activa: false,
    horarios: [],
  },
]

const canchas: Cancha[] = [1, 2, 3, 4].map((n) => ({
  id: n,
  sede_id: 1,
  nombre: `Cancha ${n}`,
  capacidad: 15,
  activa: true,
}))

const tarifas: Tarifa[] = [
  {
    id: 1,
    concepto: 'matricula',
    monto_centimos: 3000,
    vigente_desde: '2026-12-14',
    vigente_hasta: null,
  },
  {
    id: 2,
    concepto: 'mensual',
    monto_centimos: 17000,
    vigente_desde: '2026-12-14',
    vigente_hasta: null,
  },
]

function renderizar() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  })
  return render(
    <QueryClientProvider client={queryClient}>
      <AdminPage />
    </QueryClientProvider>,
  )
}

let listar: ReturnType<typeof vi.spyOn>

beforeEach(() => {
  listar = vi
    .spyOn(adminApi, 'listarInscripciones')
    .mockResolvedValue(
      pagina([inscripcion(), inscripcion({ id: 8, codigo: 'INS-0008', estado: 'anulada' })]),
    )
  vi.spyOn(adminApi, 'listarFranjas').mockResolvedValue(franjas)
  vi.spyOn(adminApi, 'capturasPendientes').mockResolvedValue({ total: 0 })
  vi.spyOn(adminApi, 'listarTarifas').mockResolvedValue(tarifas)
  vi.spyOn(adminApi, 'listarCanchas').mockResolvedValue(canchas)
  vi.spyOn(inscripcionesApi, 'obtenerOferta').mockResolvedValue(ofertaSimulada())
})

afterEach(() => vi.restoreAllMocks())

const abrir = async (codigo = 'INS-0007') =>
  fireEvent.click(await screen.findByRole('button', { name: `Ver ${codigo}` }))

const pagoPorDevolver: PagoAdmin = {
  medio: 'tarjeta_pasarela',
  estado: 'por_devolver',
  monto_confirmado_centimos: 21000,
  numero_operacion: null,
  fecha_operacion: null,
  aprobado_en: '2026-12-15T15:00:00Z',
  mp_payment_id: '1234567890',
  motivo_devolucion: 'La reserva venció antes de confirmarse el pago.',
}

describe('Pagos por devolver (VG-9)', () => {
  it('muestra una alerta por cada pago por revisar en el detalle', async () => {
    listar.mockResolvedValue(
      pagina([
        inscripcion({
          pagos_por_devolver: [
            pagoPorDevolver,
            {
              ...pagoPorDevolver,
              medio: 'yape_pasarela',
              mp_payment_id: '999',
              motivo_devolucion: null,
            },
          ],
        }),
      ]),
    )
    renderizar()
    await abrir()

    const alertas = screen.getAllByRole('alert')
    expect(alertas).toHaveLength(2)
    expect(alertas[0]).toHaveTextContent('Pago por revisar')
    expect(alertas[0]).toHaveTextContent('S/ 210.00')
    expect(alertas[0]).toHaveTextContent('Tarjeta (Mercado Pago)')
    expect(alertas[0]).toHaveTextContent('1234567890')
    expect(alertas[0]).toHaveTextContent('La reserva venció antes de confirmarse el pago.')
    expect(alertas[1]).toHaveTextContent('Yape (Mercado Pago)')
    expect(alertas[1]).toHaveTextContent('999')
  })

  it('no muestra alertas si no hay pagos por devolver', async () => {
    renderizar()
    await abrir()
    expect(screen.queryByText('Pago por revisar')).toBeNull()
  })

  it('marca en la lista las inscripciones con pagos por revisar', async () => {
    listar.mockResolvedValue(
      pagina([
        inscripcion({ pagos_por_devolver: [pagoPorDevolver] }),
        inscripcion({ id: 8, codigo: 'INS-0008' }),
      ]),
    )
    renderizar()
    const fila = (await screen.findByText('INS-0007')).closest('tr')!
    expect(within(fila).getByText('Pago por revisar')).toBeInTheDocument()
    expect(screen.getAllByText('Pago por revisar')).toHaveLength(1)
  })
})

describe('Conceptos de pago en el listado administrativo', () => {
  it('muestra matrícula, pensión y uniforme en lugar del estado de inscripción', async () => {
    listar.mockResolvedValue(
      pagina([inscripcion({ monto_uniforme_centimos: 6500, monto_total_centimos: 26500 })]),
    )

    renderizar()

    const fila = await screen.findByRole('row', { name: /INS-0007/ })
    expect(within(fila).getByText('Matrícula + Pensión mensual + Uniforme')).toBeInTheDocument()
    expect(within(fila).queryByText('Falta pagar')).toBeNull()
  })
})

describe('Captura del pago (cambio C-17)', () => {
  const captura = { id: 3, subida_en: '2026-12-15T23:40:00Z', repetida: false }

  it('muestra la captura en el detalle, pedida con la sesión, junto al registro del pago', async () => {
    listar.mockResolvedValue(pagina([inscripcion({ capturas: [captura] })]))
    const pedir = vi
      .spyOn(adminApi, 'obtenerCaptura')
      .mockResolvedValue(new Blob(['x'], { type: 'image/webp' }))
    vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:captura')
    vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => {})
    renderizar()
    await abrir()

    const imagen = await screen.findByRole('img', { name: /Captura del pago subida el/ })
    expect(imagen).toHaveAttribute('src', 'blob:captura')
    expect(pedir).toHaveBeenCalledWith(7, 3)
    expect(
      screen.getByText(
        'Coteja el movimiento en la app de Yape de la academia antes de registrar el pago.',
      ),
    ).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Registrar pago manual' })).toBeInTheDocument()
    expect(screen.queryByText(/ya se subió en otra inscripción/)).toBeNull()
  })

  it('abre la captura en un visor dentro del panel, que se cierra con Esc (VG-35)', async () => {
    listar.mockResolvedValue(pagina([inscripcion({ capturas: [captura] })]))
    vi.spyOn(adminApi, 'obtenerCaptura').mockResolvedValue(new Blob(['x']))
    const crear = vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:captura')
    const liberar = vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => {})
    const abrirPestana = vi.spyOn(window, 'open')
    renderizar()
    await abrir()

    const miniatura = await screen.findByRole('button', { name: /Ver en grande/ })
    miniatura.focus()
    fireEvent.click(miniatura)

    const visor = screen.getByRole('dialog', { name: 'Captura del pago' })
    expect(visor).toHaveAttribute('aria-modal', 'true')
    expect(within(visor).getByRole('img', { name: /Captura del pago subida el/ })).toBeVisible()
    expect(within(visor).getByRole('button', { name: 'Cerrar' })).toHaveFocus()
    expect(screen.queryByRole('link', { name: /Captura/ })).toBeNull() // sin pestaña nueva
    expect(abrirPestana).not.toHaveBeenCalled()
    const urlsCreadas = crear.mock.calls.length

    fireEvent.keyDown(document, { key: 'Escape' })

    expect(screen.queryByRole('dialog')).toBeNull()
    expect(miniatura).toHaveFocus()
    // La URL del visor se libera al cerrar.
    expect(liberar.mock.calls.length).toBeGreaterThanOrEqual(1)
    expect(urlsCreadas).toBeGreaterThanOrEqual(2) // miniatura y visor
  })

  it('el visor también se cierra con el botón Cerrar y devuelve el foco', async () => {
    listar.mockResolvedValue(pagina([inscripcion({ capturas: [captura] })]))
    vi.spyOn(adminApi, 'obtenerCaptura').mockResolvedValue(new Blob(['x']))
    vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:captura')
    vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => {})
    renderizar()
    await abrir()

    const miniatura = await screen.findByRole('button', { name: /Ver en grande/ })
    fireEvent.click(miniatura)
    fireEvent.click(screen.getByRole('button', { name: 'Cerrar' }))

    expect(screen.queryByRole('dialog')).toBeNull()
    expect(miniatura).toHaveFocus()
  })

  it('avisa si la misma imagen está en otra inscripción', async () => {
    listar.mockResolvedValue(pagina([inscripcion({ capturas: [{ ...captura, repetida: true }] })]))
    vi.spyOn(adminApi, 'obtenerCaptura').mockResolvedValue(new Blob(['x']))
    vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:captura')
    vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => {})
    renderizar()
    await abrir()

    expect(
      await screen.findByText(/Esta captura ya se subió en otra inscripción/),
    ).toBeInTheDocument()
  })

  it('marca en la lista las que tienen captura y filtra las que falta registrar', async () => {
    listar.mockResolvedValue(
      pagina([inscripcion({ capturas: [captura] }), inscripcion({ id: 8, codigo: 'INS-0008' })]),
    )
    renderizar()
    const fila = (await screen.findByText('INS-0007')).closest('tr')!
    expect(within(fila).getByText('📎 Captura')).toBeInTheDocument()
    expect(screen.getAllByText('📎 Captura')).toHaveLength(1)

    fireEvent.click(screen.getByLabelText('Con captura sin registrar'))

    await vi.waitFor(() =>
      expect(listar).toHaveBeenLastCalledWith(expect.objectContaining({ con_captura: true })),
    )
  })
})

describe('Capturas por revisar (VG-35)', () => {
  it('la cabecera muestra cuántas hay y al hacer clic aplica el filtro', async () => {
    vi.spyOn(adminApi, 'capturasPendientes').mockResolvedValue({ total: 3 })
    renderizar()
    // Desde otra pestaña también lleva a las inscripciones filtradas.
    fireEvent.click(screen.getByRole('tab', { name: 'Precios' }))

    fireEvent.click(await screen.findByRole('button', { name: /3 capturas por revisar/ }))

    expect(screen.getByRole('tab', { name: 'Inscripciones' })).toHaveAttribute(
      'aria-selected',
      'true',
    )
    expect(screen.getByLabelText('Con captura sin registrar')).toBeChecked()
    await vi.waitFor(() =>
      expect(listar).toHaveBeenLastCalledWith({ pagina: 1, con_captura: true }),
    )
  })

  it('sin capturas pendientes no muestra el aviso', async () => {
    renderizar()
    await screen.findByText('INS-0007')
    expect(screen.queryByRole('button', { name: /por revisar/ })).toBeNull()
  })

  it('se vuelve a pedir al registrar un pago', async () => {
    const contar = vi
      .spyOn(adminApi, 'capturasPendientes')
      .mockResolvedValueOnce({ total: 1 })
      .mockResolvedValue({ total: 0 })
    vi.spyOn(adminApi, 'registrarPagoManual').mockResolvedValue(
      inscripcion({ estado: 'pendiente_examen' }),
    )
    renderizar()
    expect(await screen.findByRole('button', { name: /1 captura por revisar/ })).toBeVisible()
    await abrir()
    const form = screen.getByRole('form', { name: 'Registrar pago manual' })
    fireEvent.change(within(form).getByLabelText('Código de operación'), {
      target: { value: '12345678' },
    })
    fireEvent.click(within(form).getByRole('button', { name: 'Confirmar pago' }))

    await vi.waitFor(() => expect(contar).toHaveBeenCalledTimes(2))
    await vi.waitFor(() => expect(screen.queryByRole('button', { name: /por revisar/ })).toBeNull())
  })
})

describe('Inscripciones', () => {
  it('lista y filtra por sede, franja y estado', async () => {
    renderizar()
    expect(await screen.findByText('INS-0007')).toBeInTheDocument()
    expect(screen.getAllByText('Rosa Quispe')).toHaveLength(2)

    fireEvent.change(screen.getByLabelText('Sede'), { target: { value: '2' } })
    fireEvent.change(screen.getByLabelText('Estado de inscripción'), {
      target: { value: 'vencida' },
    })

    await vi.waitFor(() =>
      expect(listar).toHaveBeenLastCalledWith({
        pagina: 1,
        sede_id: 2,
        clasificacion_pago: 'vencida',
      }),
    )
    // Solo las franjas de la sede elegida.
    const opciones = within(screen.getByLabelText('Horario')).getAllByRole('option')
    expect(opciones.map((o) => o.textContent)).toEqual([
      'Todas',
      'Cayma · 08:00–09:30 · Señoritas 13–17',
    ])
  })

  it('exporta Excel y PDF, y agrega DNI solo cuando se solicita', async () => {
    const exportarExcel = vi.spyOn(adminApi, 'exportarExcel').mockResolvedValue(new Blob(['a']))
    const exportarPdf = vi.spyOn(adminApi, 'exportarPdf').mockResolvedValue(new Blob(['b']))
    URL.createObjectURL = vi.fn(() => 'blob:reporte')
    URL.revokeObjectURL = vi.fn()
    const clic = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
    renderizar()
    await screen.findByText('INS-0007')

    fireEvent.click(screen.getByRole('button', { name: 'Exportar Excel' }))
    await vi.waitFor(() => expect(clic).toHaveBeenCalledTimes(1))
    expect(exportarExcel).toHaveBeenLastCalledWith({ pagina: 1 }, false)

    fireEvent.click(screen.getByRole('button', { name: 'Exportar PDF' }))
    await vi.waitFor(() => expect(clic).toHaveBeenCalledTimes(2))
    expect(exportarPdf).toHaveBeenLastCalledWith({ pagina: 1 }, false)

    fireEvent.click(screen.getByLabelText('Con DNI'))
    fireEvent.click(screen.getByRole('button', { name: 'Exportar Excel' }))
    await vi.waitFor(() => expect(clic).toHaveBeenCalledTimes(3))
    expect(exportarExcel).toHaveBeenLastCalledWith({ pagina: 1 }, true)
  })

  it('registra un pago manual en céntimos', async () => {
    const pagar = vi
      .spyOn(adminApi, 'registrarPagoManual')
      .mockResolvedValue(inscripcion({ estado: 'pendiente_examen' }))
    renderizar()
    await abrir()

    const form = screen.getByRole('form', { name: 'Registrar pago manual' })
    // Solo Yape (cambio C-17, D-4): sin selector de medio ni transferencia.
    expect(within(form).queryByText('Transferencia')).toBeNull()
    expect(within(form).queryByRole('radio')).toBeNull()
    fireEvent.change(within(form).getByLabelText('Medio'), { target: { value: 'plin' } })
    expect(within(form).getByLabelText('Medio')).toHaveValue('plin')
    fireEvent.change(within(form).getByLabelText('Código de operación'), {
      target: { value: 'AB12CD34' },
    })
    expect(within(form).getByLabelText('Monto recibido (S/)')).toHaveValue('200.00')
    fireEvent.click(within(form).getByRole('button', { name: 'Confirmar pago' }))

    await vi.waitFor(() => expect(pagar).toHaveBeenCalled())
    expect(pagar.mock.calls[0]).toEqual([
      7,
      expect.objectContaining({
        medio: 'plin',
        numero_operacion: 'AB12CD34',
        monto_centimos: 20000,
      }),
    ])
  })

  it('muestra el error del backend si el número de operación se repite', async () => {
    vi.spyOn(adminApi, 'registrarPagoManual').mockRejectedValue(
      new ErrorApi(409, {
        codigo: 'OPERACION_DUPLICADA',
        mensaje: 'Ese número de operación ya se registró en otro pago.',
      }),
    )
    renderizar()
    await abrir()
    const form = screen.getByRole('form', { name: 'Registrar pago manual' })
    fireEvent.change(within(form).getByLabelText('Código de operación'), {
      target: { value: '12345678' },
    })
    fireEvent.click(within(form).getByRole('button', { name: 'Confirmar pago' }))

    expect(await within(form).findByRole('alert')).toHaveTextContent('ya se registró')
  })

  it('valida el número de operación antes de enviar', async () => {
    const pagar = vi.spyOn(adminApi, 'registrarPagoManual')
    renderizar()
    await abrir()
    const form = screen.getByRole('form', { name: 'Registrar pago manual' })
    fireEvent.change(within(form).getByLabelText('Código de operación'), {
      target: { value: '12' },
    })
    fireEvent.click(within(form).getByRole('button', { name: 'Confirmar pago' }))
    expect(await within(form).findByRole('alert')).toHaveTextContent(
      'entre 6 y 20 letras o dígitos',
    )
    expect(pagar).not.toHaveBeenCalled()
  })

  it('anular exige un motivo', async () => {
    const anular = vi
      .spyOn(adminApi, 'anular')
      .mockResolvedValue(inscripcion({ estado: 'anulada' }))
    renderizar()
    await abrir()
    const form = screen.getByRole('form', { name: 'Anular inscripción' })

    fireEvent.click(within(form).getByRole('button', { name: 'Anular inscripción' }))
    expect(await within(form).findByRole('alert')).toHaveTextContent('motivo')
    expect(anular).not.toHaveBeenCalled()

    fireEvent.change(within(form).getByLabelText('Motivo'), { target: { value: ' Se mudó ' } })
    fireEvent.click(within(form).getByRole('button', { name: 'Anular inscripción' }))
    await vi.waitFor(() => expect(anular).toHaveBeenCalledWith(7, 'Se mudó'))
  })

  it('una inscripción anulada no ofrece acciones', async () => {
    renderizar()
    await abrir('INS-0008')
    expect(screen.queryByRole('form')).toBeNull()
  })

  it('permite elegir otra sede y una hora concreta de Avanzado', async () => {
    const alumno = inscripcion({ estado: 'matriculada', nivel: 'Intermedio', horario_id: 12 })
    listar.mockResolvedValue(pagina([alumno]))
    vi.mocked(adminApi.listarFranjas).mockResolvedValue([
      ...franjas,
      ...[8, 10].map((hora) => ({
        ...franjas[1],
        id: hora,
        activa: true,
        hora_inicio: String(hora).padStart(2, '0') + ':00',
        hora_fin: String(hora + 1).padStart(2, '0') + ':30',
        horarios: [{ ...franjas[0].horarios[0], id: 100 + hora }],
      })),
    ])
    const asignar = vi.spyOn(adminApi, 'asignarHorario').mockResolvedValue(alumno)
    renderizar()
    await abrir()
    const form = within(screen.getByRole('form', { name: 'Asignar horario' }))
    await form.findByRole('option', { name: 'Avanzado' })
    fireEvent.change(form.getByLabelText('Sede'), { target: { value: '2' } })
    fireEvent.change(form.getByLabelText('Nivel'), { target: { value: '3' } })
    const guardar = form.getByRole('button', { name: 'Guardar cambios' })
    expect(guardar).toBeDisabled()
    expect(form.getByRole('option', { name: /10:00/ })).toHaveValue('110')
    fireEvent.change(form.getByLabelText('Horario'), { target: { value: '110' } })
    fireEvent.click(guardar)
    await vi.waitFor(() => expect(asignar).toHaveBeenCalledWith(7, 110, 3))
  })

  it('asigna horario con un nivel de los mismos días', async () => {
    listar.mockResolvedValue(pagina([inscripcion({ estado: 'pendiente_examen' })]))
    const asignar = vi
      .spyOn(adminApi, 'asignarHorario')
      .mockResolvedValue(inscripcion({ estado: 'matriculada' }))
    renderizar()
    await abrir()
    const form = screen.getByRole('form', { name: 'Asignar horario' })

    const nivel = within(form).getByLabelText('Nivel')
    await within(nivel).findByRole('option', { name: 'Intermedio' })
    fireEvent.change(nivel, { target: { value: '3' } })
    expect(within(form).getByLabelText('Horario')).toHaveValue('11')
    fireEvent.change(nivel, { target: { value: '2' } })
    expect(within(form).getByLabelText('Horario')).toHaveValue('12')
    fireEvent.click(within(form).getByRole('button', { name: 'Guardar cambios' }))
    await vi.waitFor(() => expect(asignar).toHaveBeenCalledWith(7, 12, 2))
  })
})

describe('Precios y franjas', () => {
  it('guarda un precio nuevo en céntimos', async () => {
    const fijar = vi.spyOn(adminApi, 'fijarTarifa').mockResolvedValue(tarifas)
    renderizar()
    fireEvent.click(screen.getByRole('tab', { name: 'Precios' }))
    expect(await screen.findByText('S/ 170.00')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Agregar precio' }))

    const form = screen.getByRole('form', { name: 'Nuevo precio' })
    fireEvent.change(within(form).getByLabelText('Monto (S/)'), { target: { value: '185.5' } })
    fireEvent.click(within(form).getByRole('button', { name: 'Guardar' }))

    await vi.waitFor(() =>
      expect(fijar).toHaveBeenCalledWith(
        expect.objectContaining({ concepto: 'mensual', monto_centimos: 18550 }),
      ),
    )
  })

  it('activa y desactiva franjas', async () => {
    const cambiar = vi.spyOn(adminApi, 'cambiarFranja').mockResolvedValue(franjas[1])
    renderizar()
    fireEvent.click(screen.getByRole('tab', { name: 'Franjas' }))
    fireEvent.click(await screen.findByRole('checkbox', { name: 'Inactiva' }))
    await vi.waitFor(() => expect(cambiar).toHaveBeenCalledWith(4, { activa: true }))
  })

  it('muestra los cupos por días y edita horas y canchas', async () => {
    const cambiar = vi.spyOn(adminApi, 'cambiarFranja').mockResolvedValue(franjas[0])
    const canchasHorario = vi.spyOn(adminApi, 'cambiarCanchas').mockResolvedValue(franjas[0])
    renderizar()
    fireEvent.click(screen.getByRole('tab', { name: 'Franjas' }))
    expect(await screen.findByText('Lun-Mié-Vie: 30 cupos · 4 inscritos')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Editar Don Bosco 08:00–09:30' }))
    const horas = screen.getByRole('form', { name: 'Horas de la franja' })
    fireEvent.change(within(horas).getByLabelText('Inicio'), { target: { value: '08:30' } })
    fireEvent.change(within(horas).getByLabelText('Fin'), { target: { value: '10:00' } })
    fireEvent.click(within(horas).getByRole('button', { name: 'Guardar horas' }))
    await vi.waitFor(() =>
      expect(cambiar).toHaveBeenCalledWith(1, { hora_inicio: '08:30', hora_fin: '10:00' }),
    )

    const lmv = screen.getByRole('form', { name: 'Canchas Lunes, miércoles y viernes' })
    fireEvent.click(within(lmv).getByLabelText('Cancha 3'))
    fireEvent.click(within(lmv).getByLabelText('Cancha 4'))
    expect(within(lmv).getByText('60 cupos · 4 inscritos')).toBeInTheDocument()
    fireEvent.click(within(lmv).getByRole('button', { name: 'Guardar cupos' }))
    await vi.waitFor(() => expect(canchasHorario).toHaveBeenCalledWith(11, [1, 2, 3, 4]))
  })

  it('no guarda horas al revés', async () => {
    const cambiar = vi.spyOn(adminApi, 'cambiarFranja')
    renderizar()
    fireEvent.click(screen.getByRole('tab', { name: 'Franjas' }))
    fireEvent.click(await screen.findByRole('button', { name: 'Editar Don Bosco 08:00–09:30' }))
    const horas = screen.getByRole('form', { name: 'Horas de la franja' })
    fireEvent.change(within(horas).getByLabelText('Fin'), { target: { value: '07:00' } })
    fireEvent.click(within(horas).getByRole('button', { name: 'Guardar horas' }))
    expect(within(horas).getByRole('alert')).toHaveTextContent('posterior')
    expect(cambiar).not.toHaveBeenCalled()
  })
})

describe('Edades', () => {
  it('cambia las edades de una categoría', async () => {
    vi.spyOn(adminApi, 'listarCategorias').mockResolvedValue([
      { id: 2, nombre: 'Niños 6–9', edad_min: 6, edad_max: 9, sexo: null, edad_min_femenino: null },
    ])
    const cambiar = vi.spyOn(adminApi, 'cambiarCategoria').mockResolvedValue({
      id: 2,
      nombre: 'Niños 5–9',
      edad_min: 5,
      edad_max: 9,
      sexo: null,
      edad_min_femenino: null,
    })
    renderizar()
    fireEvent.click(screen.getByRole('tab', { name: 'Edades' }))
    const form = await screen.findByRole('form', { name: 'Categoría Niños 6–9' })
    fireEvent.change(within(form).getByLabelText('Nombre'), { target: { value: 'Niños 5–9' } })
    fireEvent.change(within(form).getByLabelText('Edad mínima'), { target: { value: '5' } })
    fireEvent.click(within(form).getByRole('button', { name: 'Guardar' }))
    await vi.waitFor(() =>
      expect(cambiar).toHaveBeenCalledWith(2, {
        nombre: 'Niños 5–9',
        edad_min: 5,
        edad_max: 9,
        sexo: null,
        edad_min_femenino: null,
      }),
    )
  })

  it('guarda la edad mínima para mujeres de una categoría mixta (VG-38)', async () => {
    const noche = {
      id: 5,
      nombre: 'Varones y damas mayores',
      edad_min: 6,
      edad_max: 99,
      sexo: null,
      edad_min_femenino: 18,
    }
    vi.spyOn(adminApi, 'listarCategorias').mockResolvedValue([noche])
    const cambiar = vi
      .spyOn(adminApi, 'cambiarCategoria')
      .mockResolvedValue({ ...noche, edad_min_femenino: 21 })
    renderizar()
    fireEvent.click(screen.getByRole('tab', { name: 'Edades' }))
    const form = await screen.findByRole('form', { name: 'Categoría Varones y damas mayores' })
    const campo = within(form).getByLabelText('Edad mínima para mujeres (si es mixta)')
    expect(campo).toHaveValue(18)
    fireEvent.change(campo, { target: { value: '21' } })
    fireEvent.click(within(form).getByRole('button', { name: 'Guardar' }))
    await vi.waitFor(() =>
      expect(cambiar).toHaveBeenCalledWith(5, {
        nombre: 'Varones y damas mayores',
        edad_min: 6,
        edad_max: 99,
        sexo: null,
        edad_min_femenino: 21,
      }),
    )
  })

  it('no guarda una edad mínima para mujeres menor que la mínima', async () => {
    vi.spyOn(adminApi, 'listarCategorias').mockResolvedValue([])
    const crear = vi.spyOn(adminApi, 'crearCategoria')
    renderizar()
    fireEvent.click(screen.getByRole('tab', { name: 'Edades' }))
    fireEvent.click(await screen.findByRole('button', { name: 'Agregar categoría' }))
    const form = await screen.findByRole('form', { name: 'Nueva categoría' })
    fireEvent.change(within(form).getByLabelText('Nombre'), { target: { value: 'Mixta' } })
    fireEvent.change(within(form).getByLabelText('Edad mínima'), { target: { value: '10' } })
    fireEvent.change(within(form).getByLabelText('Edad máxima'), { target: { value: '20' } })
    fireEvent.change(within(form).getByLabelText('Edad mínima para mujeres (si es mixta)'), {
      target: { value: '9' },
    })
    fireEvent.click(within(form).getByRole('button', { name: 'Crear categoría' }))
    expect(within(form).getByRole('alert')).toHaveTextContent('mujeres no puede ser menor')
    expect(crear).not.toHaveBeenCalled()
  })

  it('el campo de mujeres solo aplica a categorías mixtas', async () => {
    vi.spyOn(adminApi, 'listarCategorias').mockResolvedValue([])
    renderizar()
    fireEvent.click(screen.getByRole('tab', { name: 'Edades' }))
    fireEvent.click(await screen.findByRole('button', { name: 'Agregar categoría' }))
    const form = await screen.findByRole('form', { name: 'Nueva categoría' })
    const campo = within(form).getByLabelText('Edad mínima para mujeres (si es mixta)')
    expect(campo).toBeEnabled()
    fireEvent.change(within(form).getByLabelText('Quiénes'), { target: { value: 'F' } })
    expect(campo).toBeDisabled()
  })

  it('no guarda una edad máxima menor que la mínima', async () => {
    vi.spyOn(adminApi, 'listarCategorias').mockResolvedValue([])
    const crear = vi.spyOn(adminApi, 'crearCategoria')
    renderizar()
    fireEvent.click(screen.getByRole('tab', { name: 'Edades' }))
    fireEvent.click(await screen.findByRole('button', { name: 'Agregar categoría' }))
    const form = await screen.findByRole('form', { name: 'Nueva categoría' })
    fireEvent.change(within(form).getByLabelText('Nombre'), { target: { value: 'Varones 18+' } })
    fireEvent.change(within(form).getByLabelText('Edad mínima'), { target: { value: '18' } })
    fireEvent.change(within(form).getByLabelText('Edad máxima'), { target: { value: '10' } })
    fireEvent.click(within(form).getByRole('button', { name: 'Crear categoría' }))
    expect(within(form).getByRole('alert')).toHaveTextContent('menor que la mínima')
    expect(crear).not.toHaveBeenCalled()
  })
})
