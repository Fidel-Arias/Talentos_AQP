import { ErrorApi } from '../../api/client'

/** Mensaje general y errores por campo a partir de un error de la API. */
export function leerError(error: unknown): { mensaje: string; campos: Record<string, string> } {
  if (!(error instanceof ErrorApi)) {
    return { mensaje: 'No se pudo conectar con el servidor.', campos: {} }
  }
  const campos: Record<string, string> = {}
  for (const d of error.detalle ?? []) campos[d.campo] ??= d.mensaje
  return { mensaje: error.message, campos }
}
