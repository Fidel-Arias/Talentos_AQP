import { afterEach, describe, expect, it, vi } from 'vitest'
import { ErrorApi } from '../../api/client'
import { apiReal } from './api'
import type { NuevaInscripcion } from './tipos'

// Con VITE_USAR_MOCKS distinto de "true", el frontend usa apiReal (VG-8).
// Aquí se comprueba que llama a las rutas y con los métodos del contrato.

function responder(cuerpo: unknown, status = 200) {
  const fetch = vi.fn(async () => Response.json(cuerpo, { status }))
  vi.stubGlobal('fetch', fetch)
  return fetch
}

function llamada(fetch: ReturnType<typeof responder>) {
  const [url, opciones] = fetch.mock.calls[0] as unknown as [string, RequestInit]
  return { url, metodo: opciones.method ?? 'GET', cuerpo: opciones.body }
}

afterEach(() => vi.unstubAllGlobals())

describe('API real de inscripciones', () => {
  it('pide la oferta', async () => {
    const fetch = responder({ periodo: {} })
    await apiReal.obtenerOferta()
    expect(llamada(fetch)).toMatchObject({ url: '/api/v1/inscripciones/oferta', metodo: 'GET' })
  })

  it('pide las sugerencias con la fecha de nacimiento y el sexo', async () => {
    const fetch = responder({ edad: 13, categorias: [], franjas: [] })
    await apiReal.obtenerSugerencias('2013-05-10', 'F')
    expect(llamada(fetch).url).toBe(
      '/api/v1/inscripciones/oferta/sugerencias?fecha_nacimiento=2013-05-10&sexo=F',
    )
  })

  it('crea la inscripción con POST', async () => {
    const fetch = responder({ id: 1 }, 201)
    const datos: NuevaInscripcion = {
      alumno: {
        nombres: 'Ana',
        apellidos: 'Pérez',
        dni: '71234512',
        fecha_nacimiento: '2013-05-10',
        sexo: 'F',
      },
      franja_id: 1,
      nivel_id: 1,
      plan: 'mensual',
      compra_uniforme: false,
      consentimiento: { parentesco: 'madre', declara_representacion: true, version: '2027-01' },
    }
    await apiReal.crearInscripcion(datos)
    const { url, metodo, cuerpo } = llamada(fetch)
    expect([url, metodo]).toEqual(['/api/v1/inscripciones', 'POST'])
    expect(JSON.parse(cuerpo as string)).toEqual(datos)
  })

  it('pide el contacto y las formas de pago del sitio', async () => {
    const sitio = { whatsapp: '51900000000', pago_en_linea: false, pago_manual: true }
    const fetch = responder(sitio)
    expect(await apiReal.obtenerSitio()).toEqual(sitio)
    expect(llamada(fetch)).toMatchObject({ url: '/api/v1/inscripciones/sitio', metodo: 'GET' })
  })

  it('lista mis inscripciones', async () => {
    const fetch = responder([])
    expect(await apiReal.listarInscripciones()).toEqual([])
    expect(llamada(fetch)).toMatchObject({ url: '/api/v1/inscripciones', metodo: 'GET' })
  })

  it('inicia el pago con POST a /pagos y devuelve el init_point', async () => {
    const fetch = responder(
      { init_point: 'https://www.mercadopago.com.pe/checkout/v1/redirect?pref_id=1' },
      201,
    )
    const preferencia = await apiReal.iniciarPago(5)
    expect(llamada(fetch)).toMatchObject({ url: '/api/v1/inscripciones/5/pagos', metodo: 'POST' })
    expect(preferencia.init_point).toContain('mercadopago')
  })

  it('verifica el pago con POST a /pagos/verificar', async () => {
    const fetch = responder({ id: 5, estado: 'pendiente_examen' })
    const actualizada = await apiReal.verificarPago(5)
    expect(llamada(fetch)).toMatchObject({
      url: '/api/v1/inscripciones/5/pagos/verificar',
      metodo: 'POST',
    })
    expect(actualizada.estado).toBe('pendiente_examen')
  })

  it('traduce el error del backend', async () => {
    responder({ codigo: 'CUPO_AGOTADO', mensaje: 'La franja ya no tiene cupos disponibles.' }, 409)
    const error = await apiReal.listarInscripciones().catch((e: unknown) => e)
    expect(error).toBeInstanceOf(ErrorApi)
    expect(error).toMatchObject({ status: 409, codigo: 'CUPO_AGOTADO' })
  })
})
