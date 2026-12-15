import { ErrorApi } from '../../api/client'

/** Mensaje para la secretaria: el del backend o, si es un error de validación, el del campo. */
export function mensajeError(e: unknown): string {
  if (e instanceof ErrorApi && e.codigo !== 'ERROR_RED') {
    const campo = e.detalle?.[0]
    return campo ? `${e.message} (${campo.campo}: ${campo.mensaje})` : e.message
  }
  return 'No pudimos conectar con el servidor. Inténtalo de nuevo.'
}
