import { fireEvent, render, screen, within } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ErrorApi } from '../../api/client'
import { inscripcionesApi } from '../inscripciones/api'
import { ofertaSimulada } from '../inscripciones/mocks/oferta'
import AdminPage from './AdminPage'
import { adminApi } from './api'
import type { FranjaAdmin, InscripcionAdmin, PaginaInscripciones, Tarifa } from './tipos'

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
    monto_total_centimos: 20000,
    fecha_inicio: '2027-03-01',
    reserva_expira_en: new Date(Date.now() + 20 * 60_000).toISOString(),
    motivo_anulacion: null,
    franja_id: 1,
    horario_id: null,
    apoderado: { nombres: 'Rosa', apellidos: 'Quispe', correo: 'rosa@x.pe', telefono: '987654321' },
    pago: null,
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
    categoria: 'Señoritas 13–17',
    hora_inicio: '08:00',
    hora_fin: '09:30',
    activa: true,
    horarios: [
      { id: 11, dias: { codigo: 'LMV', nombre: 'Lunes, miércoles y viernes' }, activo: true },
      { id: 12, dias: { codigo: 'MJS', nombre: 'Martes, jueves y sábado' }, activo: true },
    ],
  },
  {
    id: 4,
    sede_id: 2,
    sede: 'Cayma',
    categoria: 'Señoritas 13–17',
    hora_inicio: '08:00',
    hora_fin: '09:30',
    activa: false,
    horarios: [],
  },
]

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
  vi.spyOn(adminApi, 'listarTarifas').mockResolvedValue(tarifas)
  vi.spyOn(inscripcionesApi, 'obtenerOferta').mockResolvedValue(ofertaSimulada())
})

afterEach(() => vi.restoreAllMocks())

const abrir = async (codigo = 'INS-0007') =>
  fireEvent.click(await screen.findByRole('button', { name: `Ver ${codigo}` }))

describe('Inscripciones', () => {
  it('lista y filtra por sede, franja y estado', async () => {
    renderizar()
    expect(await screen.findByText('INS-0007')).toBeInTheDocument()
    expect(screen.getAllByText('Rosa Quispe')).toHaveLength(2)

    fireEvent.change(screen.getByLabelText('Sede'), { target: { value: '2' } })
    fireEvent.change(screen.getByLabelText('Estado'), { target: { value: 'vencida' } })

    await vi.waitFor(() =>
      expect(listar).toHaveBeenLastCalledWith({ pagina: 1, sede_id: 2, estado: 'vencida' }),
    )
    // Solo las franjas de la sede elegida.
    const opciones = within(screen.getByLabelText('Franja')).getAllByRole('option')
    expect(opciones.map((o) => o.textContent)).toEqual([
      'Todas',
      'Cayma · 08:00–09:30 · Señoritas 13–17',
    ])
  })

  it('exporta el CSV con o sin DNI', async () => {
    const exportar = vi.spyOn(adminApi, 'exportarCsv').mockResolvedValue(new Blob(['a']))
    URL.createObjectURL = vi.fn(() => 'blob:csv')
    URL.revokeObjectURL = vi.fn()
    const clic = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
    renderizar()
    await screen.findByText('INS-0007')

    fireEvent.click(screen.getByRole('button', { name: 'Exportar CSV' }))
    await vi.waitFor(() => expect(clic).toHaveBeenCalledTimes(1))
    expect(exportar).toHaveBeenLastCalledWith({ pagina: 1 }, false)

    fireEvent.click(screen.getByLabelText('Con DNI'))
    fireEvent.click(screen.getByRole('button', { name: 'Exportar CSV' }))
    await vi.waitFor(() => expect(clic).toHaveBeenCalledTimes(2))
    expect(exportar).toHaveBeenLastCalledWith({ pagina: 1 }, true)
  })

  it('registra un pago manual en céntimos', async () => {
    const pagar = vi
      .spyOn(adminApi, 'registrarPagoManual')
      .mockResolvedValue(inscripcion({ estado: 'pendiente_examen' }))
    renderizar()
    await abrir()

    const form = screen.getByRole('form', { name: 'Registrar pago manual' })
    fireEvent.click(within(form).getByLabelText('Transferencia'))
    fireEvent.change(within(form).getByLabelText('N.º de operación'), {
      target: { value: '00123456' },
    })
    expect(within(form).getByLabelText('Monto recibido (S/)')).toHaveValue('200.00')
    fireEvent.click(within(form).getByRole('button', { name: 'Confirmar pago' }))

    await vi.waitFor(() => expect(pagar).toHaveBeenCalled())
    expect(pagar.mock.calls[0]).toEqual([
      7,
      expect.objectContaining({
        medio: 'transferencia',
        numero_operacion: '00123456',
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
    fireEvent.change(within(form).getByLabelText('N.º de operación'), {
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
    fireEvent.change(within(form).getByLabelText('N.º de operación'), { target: { value: '12' } })
    fireEvent.click(within(form).getByRole('button', { name: 'Confirmar pago' }))
    expect(await within(form).findByRole('alert')).toHaveTextContent('entre 6 y 20 dígitos')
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

  it('asigna horario con un nivel de los mismos días', async () => {
    listar.mockResolvedValue(pagina([inscripcion({ estado: 'pendiente_examen' })]))
    const asignar = vi
      .spyOn(adminApi, 'asignarHorario')
      .mockResolvedValue(inscripcion({ estado: 'matriculada' }))
    renderizar()
    await abrir()
    const form = screen.getByRole('form', { name: 'Asignar horario' })

    fireEvent.change(within(form).getByLabelText('Horario'), { target: { value: '12' } })
    // MJS: solo Básico e Intermedio.
    await vi.waitFor(() =>
      expect(
        within(within(form).getByLabelText('Nivel'))
          .getAllByRole('option')
          .map((o) => o.textContent),
      ).toEqual(['Básico', 'Intermedio']),
    )
    fireEvent.click(within(form).getByRole('button', { name: 'Asignar' }))
    await vi.waitFor(() => expect(asignar).toHaveBeenCalledWith(7, 12, 1))
  })
})

describe('Precios y franjas', () => {
  it('guarda un precio nuevo en céntimos', async () => {
    const fijar = vi.spyOn(adminApi, 'fijarTarifa').mockResolvedValue(tarifas)
    renderizar()
    fireEvent.click(screen.getByRole('tab', { name: 'Precios' }))
    expect(await screen.findByText('S/ 170.00')).toBeInTheDocument()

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
    await vi.waitFor(() => expect(cambiar).toHaveBeenCalledWith(4, true))
  })
})
