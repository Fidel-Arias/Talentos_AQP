import { ErrorApi } from '../../api/client'

export type AccionError = 'volver_horario' | 'mis_inscripciones' | 'contactar' | 'reintentar'

export interface ErrorInscripcion {
  mensaje: string
  accion?: AccionError
}

const MENSAJES: Record<string, ErrorInscripcion> = {
  CUPO_AGOTADO: {
    mensaje: 'Esta franja se llenó para ese nivel hace un momento. Elige otra franja.',
    accion: 'volver_horario',
  },
  MATRICULA_DUPLICADA: {
    mensaje: 'Este alumno ya tiene una inscripción activa en este periodo.',
    accion: 'mis_inscripciones',
  },
  CATEGORIA_INCOMPATIBLE: {
    mensaje: 'Esta franja no corresponde a la edad del alumno. Elige otra franja.',
    accion: 'volver_horario',
  },
  NIVEL_SIN_HORARIO: {
    mensaje: 'Ese nivel no entrena en la franja elegida. Elige otro nivel u otra franja.',
    accion: 'volver_horario',
  },
  MAYOR_DE_EDAD: {
    mensaje:
      'Por ahora las inscripciones en línea son solo para menores de 18 años. Comunícate con la academia.',
    accion: 'contactar',
  },
  ALUMNO_YA_REGISTRADO: {
    mensaje: 'No pudimos registrar este DNI. Comunícate con la academia.',
    accion: 'contactar',
  },
  RESERVA_VENCIDA: {
    mensaje: 'Tu reserva venció. Puedes volver a reservar si aún hay cupo.',
    accion: 'volver_horario',
  },
}

/** Traduce un error de la API al mensaje y la acción que muestra el asistente. */
export function errorInscripcion(e: unknown): ErrorInscripcion {
  if (!(e instanceof ErrorApi) || e.codigo === 'ERROR_RED') {
    return {
      mensaje: 'No pudimos conectar. Revisa tu internet e inténtalo de nuevo.',
      accion: 'reintentar',
    }
  }
  return MENSAJES[e.codigo] ?? { mensaje: e.message }
}
