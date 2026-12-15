import { afterEach, describe, expect, it, vi } from 'vitest'
import { apiGet, ErrorApi, fijarSesion, puedeHaberSesion, type RespuestaToken } from './client'

function sesion(token: string): RespuestaToken {
  return {
    access_token: token,
    token_type: 'bearer',
    expires_in: 900,
    usuario: {
      id: 1,
      nombres: 'Ana',
      apellidos: 'P',
      correo: 'a@x.pe',
      telefono: null,
      rol: 'admin',
    },
  }
}

const json = (cuerpo: unknown, status = 200) =>
  new Response(JSON.stringify(cuerpo), { status, headers: { 'Content-Type': 'application/json' } })

const autorizacion = (llamada: unknown[]) =>
  new Headers((llamada[1] as RequestInit).headers).get('Authorization')

describe('cliente de la API', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
    fijarSesion(null)
  })

  it('envía el access token como Bearer', async () => {
    const fetchMock = vi.fn().mockResolvedValue(json({ ok: true }))
    vi.stubGlobal('fetch', fetchMock)
    fijarSesion(sesion('token-1'))

    await apiGet('/algo')

    expect(autorizacion(fetchMock.mock.calls[0])).toBe('Bearer token-1')
  })

  it('ante un 401 renueva el token y reintenta una sola vez', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(json({ codigo: 'NO_AUTENTICADO', mensaje: 'x' }, 401))
      .mockResolvedValueOnce(json(sesion('token-2')))
      .mockResolvedValueOnce(json({ ok: true }))
    vi.stubGlobal('fetch', fetchMock)
    fijarSesion(sesion('token-1'))

    await expect(apiGet('/algo')).resolves.toEqual({ ok: true })

    expect(fetchMock).toHaveBeenCalledTimes(3)
    expect(fetchMock.mock.calls[1][0]).toBe('/api/v1/auth/refresh')
    expect(autorizacion(fetchMock.mock.calls[2])).toBe('Bearer token-2')
  })

  it('si el refresh falla, cierra la sesión y propaga el 401', async () => {
    const no = json({ codigo: 'NO_AUTENTICADO', mensaje: 'x' }, 401)
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(no)
      .mockResolvedValueOnce(json({ codigo: 'NO_AUTENTICADO', mensaje: 'x' }, 401))
    vi.stubGlobal('fetch', fetchMock)
    fijarSesion(sesion('token-1'))

    const error = await apiGet('/algo').catch((e: unknown) => e)

    expect(error).toBeInstanceOf(ErrorApi)
    expect((error as ErrorApi).status).toBe(401)
    expect(fetchMock).toHaveBeenCalledTimes(2)
  })
})

describe('marca de sesión', () => {
  it('se guarda al iniciar sesión y se borra al cerrarla, sin guardar el token', () => {
    fijarSesion(sesion('token-secreto'))
    expect(puedeHaberSesion()).toBe(true)
    expect(JSON.stringify({ ...localStorage })).not.toContain('token-secreto')

    fijarSesion(null)
    expect(puedeHaberSesion()).toBe(false)
  })
})
