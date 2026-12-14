// Cliente HTTP para la API. Todas las rutas van con el prefijo /api/v1.
// Los errores del backend llegan con el formato único { codigo, mensaje } (diseño 7.12).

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

const BASE = '/api/v1'

export async function api<T>(ruta: string, opciones: RequestInit = {}): Promise<T> {
  const respuesta = await fetch(`${BASE}${ruta}`, {
    ...opciones,
    headers: { 'Content-Type': 'application/json', ...opciones.headers },
  })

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

  if (respuesta.status === 204) return undefined as T
  return (await respuesta.json()) as T
}

export const apiGet = <T>(ruta: string) => api<T>(ruta)
export const apiPost = <T>(ruta: string, cuerpo: unknown) =>
  api<T>(ruta, { method: 'POST', body: JSON.stringify(cuerpo) })
