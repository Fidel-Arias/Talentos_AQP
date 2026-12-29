import { afterEach, describe, expect, it, vi } from 'vitest'
import { adminApi } from './api'

// Rutas y métodos del contrato de /api/v1/inscripciones/admin.

function responder(cuerpo: unknown = {}) {
  const fetch = vi.fn(async () => Response.json(cuerpo))
  vi.stubGlobal('fetch', fetch)
  return fetch
}

const llamada = (fetch: ReturnType<typeof responder>) => {
  const [url, opciones] = fetch.mock.calls[0] as unknown as [string, RequestInit]
  return [opciones.method ?? 'GET', url, opciones.body ? JSON.parse(opciones.body as string) : null]
}

afterEach(() => vi.unstubAllGlobals())

describe('API admin', () => {
  it('lista con filtros y omite los vacíos', async () => {
    const fetch = responder({ items: [] })
    await adminApi.listarInscripciones({ sede_id: 2, estado: 'vencida', pagina: 1 })
    expect(llamada(fetch)).toEqual([
      'GET',
      '/api/v1/inscripciones/admin/inscripciones?sede_id=2&estado=vencida&pagina=1',
      null,
    ])
  })

  it('exporta Excel y PDF con filtros y DNI solo si se pide', async () => {
    const fetch = responder()
    await adminApi.exportarExcel(
      { franja_id: 3, con_captura: true, incluir_anuladas: true, pagina: 4 },
      false,
    )
    expect(llamada(fetch)[1]).toBe(
      '/api/v1/inscripciones/admin/inscripciones.xlsx?franja_id=3&con_captura=true&incluir_anuladas=true',
    )

    const otro = responder()
    await adminApi.exportarExcel({}, true)
    expect(llamada(otro)[1]).toBe('/api/v1/inscripciones/admin/inscripciones.xlsx?incluir_dni=true')

    const pdf = responder()
    await adminApi.exportarPdf({ estado: 'vencida', incluir_anuladas: true }, false)
    expect(llamada(pdf)[1]).toBe(
      '/api/v1/inscripciones/admin/inscripciones.pdf?estado=vencida&incluir_anuladas=true',
    )
  })

  it('acciones sobre la inscripción, tarifas y franjas', async () => {
    let fetch = responder()
    await adminApi.anular(7, 'motivo')
    expect(llamada(fetch)).toEqual([
      'POST',
      '/api/v1/inscripciones/admin/inscripciones/7/anulacion',
      { motivo: 'motivo' },
    ])
    fetch = responder()
    await adminApi.asignarHorario(7, 12, 1)
    expect(llamada(fetch)).toEqual([
      'POST',
      '/api/v1/inscripciones/admin/inscripciones/7/horario',
      { horario_id: 12, nivel_id: 1 },
    ])
    fetch = responder([])
    await adminApi.fijarTarifa({
      concepto: 'mensual',
      monto_centimos: 18000,
      vigente_desde: '2027-01-01',
    })
    expect(llamada(fetch)[0]).toBe('PATCH')
    fetch = responder()
    await adminApi.cambiarFranja(4, { activa: false })
    expect(llamada(fetch)).toEqual([
      'PATCH',
      '/api/v1/inscripciones/admin/franjas/4',
      { activa: false },
    ])
    fetch = responder()
    await adminApi.cambiarCanchas(11, [1, 2, 3])
    expect(llamada(fetch)).toEqual([
      'PATCH',
      '/api/v1/inscripciones/admin/horarios/11',
      { canchas: [1, 2, 3] },
    ])
    fetch = responder()
    const nueva = {
      sede_id: 1,
      categoria_id: 2,
      hora_inicio: '16:00',
      hora_fin: '17:30',
      canchas: [1, 2],
    }
    await adminApi.crearFranja(nueva)
    expect(llamada(fetch)).toEqual(['POST', '/api/v1/inscripciones/admin/franjas', nueva])
  })
})
