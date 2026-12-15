// Cliente HTTP para la API. Todas las rutas van con el prefijo /api/v1.
// Los errores del backend llegan con el formato único { codigo, mensaje } (diseño 7.12).
//
// Autenticación (VG-25): el access token vive SOLO en memoria (nunca en localStorage).
// El refresh token es una cookie httpOnly que el navegador envía a /api/v1/auth.
// Si una petición recibe 401, se renueva el access token una vez y se reintenta.

export interface ErrorApiCuerpo {
  codigo: string
  mensaje: string
  detalle?: { campo: string; mensaje: string }[]
}

export class ErrorApi extends Error {
  readonly codigo: string
  readonly status: number
  readonly detalle?: ErrorApiCuerpo['detalle']

  constructor(status: number, cuerpo: ErrorApiCuerpo) {
    super(cuerpo.mensaje)
    this.status = status
    this.codigo = cuerpo.codigo
    this.detalle = cuerpo.detalle
  }
}

export type Rol = 'apoderado' | 'entrenador' | 'admin'

export interface Usuario {
  id: number
  nombres: string
  apellidos: string
  correo: string
  telefono: string | null
  rol: Rol
}

export interface RespuestaToken {
  access_token: string
  token_type: 'bearer'
  expires_in: number
  usuario: Usuario
}

const BASE = '/api/v1'
const RUTA_REFRESH = '/auth/refresh'

// --- Token de acceso en memoria ------------------------------------------------

let tokenAcceso: string | null = null
type Oyente = (sesion: RespuestaToken | null) => void
const oyentes = new Set<Oyente>()

// Marca (sin datos ni tokens) de que este navegador inició sesión. La cookie de refresh es
// httpOnly y JavaScript no puede verla: sin esta marca, cada visita anónima pediría un
// refresh que el backend rechaza con 401 y el navegador lo anota en la consola.
const MARCA_SESION = 'talentos.hay-sesion'

/** ¿Vale la pena pedir un refresh al cargar la página? */
export function puedeHaberSesion(): boolean {
  try {
    return localStorage.getItem(MARCA_SESION) === '1'
  } catch {
    return true // almacenamiento bloqueado: se intenta igual, como antes
  }
}

export function fijarSesion(sesion: RespuestaToken | null) {
  tokenAcceso = sesion?.access_token ?? null
  try {
    if (sesion) localStorage.setItem(MARCA_SESION, '1')
    else localStorage.removeItem(MARCA_SESION)
  } catch {
    // Modo privado o almacenamiento bloqueado: la sesión funciona igual
  }
  oyentes.forEach((oyente) => oyente(sesion))
}

/** Avisa cada vez que la sesión cambia (login, refresh, logout o refresh fallido). */
export function alCambiarSesion(oyente: Oyente): () => void {
  oyentes.add(oyente)
  return () => oyentes.delete(oyente)
}

let renovacionEnCurso: Promise<RespuestaToken | null> | null = null

/**
 * Renueva el access token con la cookie de refresh. Las llamadas simultáneas comparten
 * la misma petición: enviar dos veces el mismo refresh haría que el backend lo tome
 * como reuso y cierre la sesión.
 */
export function renovarSesion(): Promise<RespuestaToken | null> {
  renovacionEnCurso ??= (async () => {
    try {
      const sesion = await peticion<RespuestaToken>(RUTA_REFRESH, { method: 'POST' }, false)
      fijarSesion(sesion)
      return sesion
    } catch {
      fijarSesion(null)
      return null
    } finally {
      renovacionEnCurso = null
    }
  })()
  return renovacionEnCurso
}

// --- Peticiones -----------------------------------------------------------------

/** Envía la petición con el token, renueva tras un 401 y lanza ErrorApi si falla. */
async function enviar(ruta: string, opciones: RequestInit, reintentar: boolean): Promise<Response> {
  const headers = new Headers(opciones.headers)
  if (opciones.body !== undefined && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }
  if (tokenAcceso && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${tokenAcceso}`)
  }

  const respuesta = await fetch(`${BASE}${ruta}`, {
    ...opciones,
    headers,
    credentials: 'same-origin',
  })

  // 401 con un token enviado: probablemente venció. Se renueva y se reintenta una vez.
  if (respuesta.status === 401 && reintentar && tokenAcceso && !ruta.startsWith('/auth/')) {
    const sesion = await renovarSesion()
    if (sesion) return enviar(ruta, opciones, false)
  }

  if (!respuesta.ok) {
    let cuerpo: ErrorApiCuerpo = {
      codigo: 'ERROR_RED',
      mensaje: 'No se pudo conectar con el servidor.',
    }
    try {
      cuerpo = (await respuesta.json()) as ErrorApiCuerpo
    } catch {
      // Respuesta sin JSON: se usa el mensaje genérico.
    }
    throw new ErrorApi(respuesta.status, cuerpo)
  }
  return respuesta
}

async function peticion<T>(ruta: string, opciones: RequestInit, reintentar: boolean): Promise<T> {
  const respuesta = await enviar(ruta, opciones, reintentar)
  if (respuesta.status === 204) return undefined as T
  return (await respuesta.json()) as T
}

export function api<T>(ruta: string, opciones: RequestInit = {}): Promise<T> {
  return peticion<T>(ruta, opciones, true)
}

export const apiGet = <T>(ruta: string) => api<T>(ruta)
export const apiPost = <T>(ruta: string, cuerpo?: unknown) =>
  api<T>(ruta, {
    method: 'POST',
    body: cuerpo === undefined ? undefined : JSON.stringify(cuerpo),
  })

export const apiPatch = <T>(ruta: string, cuerpo: unknown) =>
  api<T>(ruta, { method: 'PATCH', body: JSON.stringify(cuerpo) })

/** POST de un archivo como cuerpo crudo (la captura del pago, cambio C-17). */
export const apiSubir = <T>(ruta: string, archivo: Blob) =>
  api<T>(ruta, {
    method: 'POST',
    body: archivo,
    headers: { 'Content-Type': archivo.type || 'application/octet-stream' },
  })

/** GET de un archivo (por ejemplo, un PDF) con la sesión del usuario. */
export async function apiArchivo(ruta: string): Promise<Blob> {
  const respuesta = await enviar(ruta, {}, true)
  return respuesta.blob()
}
