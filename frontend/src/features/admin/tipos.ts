// Contrato de /api/v1/inscripciones/admin (VG-11). Sale de backend/app/modules/inscripciones/
// schemas.py (sección "Panel admin"). Montos en céntimos y horas "HH:MM" de Lima.
import type {
  EstadoInscripcion,
  Inscripcion,
  Sexo,
  TallaUniforme,
  Plan,
  Parentesco,
} from '../inscripciones/tipos'

// 'transferencia' sigue en los pagos históricos y en el comprobante; el panel ya no la registra.
export type MedioManual = 'yape_directo' | 'transferencia' | 'efectivo' | 'plin'
export type MedioPago = MedioManual | 'yape_pasarela' | 'tarjeta_pasarela'
export type EstadoPago = 'pendiente' | 'aprobado' | 'rechazado' | 'por_devolver' | 'devuelto'
export type MotivoRetiro = 'reserva_vencida' | 'matricula_duplicada'
export type Concepto = 'matricula' | 'mensual' | 'semestral' | 'anual' | 'uniforme'

export interface PagoAdmin {
  medio: MedioPago
  estado: EstadoPago
  monto_confirmado_centimos: number | null
  numero_operacion: string | null
  fecha_operacion: string | null
  aprobado_en: string | null
  mp_payment_id: string | null // número de pago en Mercado Pago
  motivo_devolucion: string | null // por qué hay que revisarlo: devolverlo, o Mercado Pago lo revirtió (pago por revisar)
}

export interface InscripcionAdmin extends Inscripcion {
  franja_id: number
  horario_id: number | null
  apoderado: { nombres: string; apellidos: string; correo: string; telefono: string | null }
  pago: PagoAdmin | null
  /** Pagos que la secretaria debe revisar: aprobados que no se aplican (por devolver) o ya aplicados que Mercado Pago revirtió (VG-9). */
  pagos_por_devolver: PagoAdmin[]
}

export interface PaginaInscripciones {
  items: InscripcionAdmin[]
  total: number
  pagina: number
  por_pagina: number
}

export interface FiltrosInscripciones {
  sede_id?: number
  franja_id?: number
  nivel_id?: number
  clasificacion_pago?: 'en_revision' | 'pagado_sin_uniforme' | 'pagado_con_uniforme' | 'vencida'
  estado?: EstadoInscripcion
  /** Con captura del pago subida y sin pago registrado (cambio C-17). */
  con_captura?: boolean
  incluir_anuladas?: boolean
  pagina?: number
}

/** Pago que se registra al crear una inscripción desde el panel. */
export interface PagoManual {
  medio: 'yape_directo' | 'efectivo' | 'plin'
  numero_operacion?: string
  fecha_operacion: string // ISO date
  monto_centimos: number
}

/** GET /inscripciones/admin/inscripciones/capturas-pendientes (VG-35). */
export interface CapturasPendientes {
  total: number
}

export interface CuentaApoderadoNueva {
  nombres?: string
  apellidos?: string
  correo?: string
  telefono?: string
  contrasena?: string
}

export interface AlumnoAdminNuevo {
  nombres?: string
  apellidos?: string
  dni?: string
  fecha_nacimiento?: string
  sexo?: Sexo
}

export interface InscripcionAdminNueva {
  alumno: AlumnoAdminNuevo
  franja_id: number
  nivel_id: number
  plan: Plan
  talla_uniforme: TallaUniforme | null
  consentimiento?: {
    parentesco: Parentesco
    declara_representacion: true
    version: string
  }
}

export interface InscripcionAdminEntrada {
  apoderado?: CuentaApoderadoNueva
  inscripcion: InscripcionAdminNueva
  resultado: 'pagada' | 'anulada'
  pago?: PagoManual
  motivo_anulacion?: string
  incompleta?: boolean
}

export interface CompletarInscripcionAdmin {
  alumno: AlumnoAdminNuevo
  apoderado?: {
    nombres?: string
    apellidos?: string
    correo?: string
    telefono?: string
    contrasena?: string
  }
}

export interface Tarifa {
  id: number
  concepto: Concepto
  monto_centimos: number
  vigente_desde: string
  vigente_hasta: string | null
}

/** GET/PATCH /inscripciones/admin/periodo */
export interface Periodo {
  id: number
  nombre: string
  fecha_inicio_clases: string
  fecha_corte_edad: string
  fecha_fin: string
  minutos_reserva: number
  inscripciones_abiertas: boolean
}

export type CambioPeriodo = Pick<
  Periodo,
  | 'fecha_inicio_clases'
  | 'fecha_corte_edad'
  | 'fecha_fin'
  | 'minutos_reserva'
  | 'inscripciones_abiertas'
>

export interface NuevaTarifa {
  concepto: Concepto
  monto_centimos: number
  vigente_desde: string
}

export interface HorarioAdmin {
  id: number
  dias: { codigo: string; nombre: string }
  activo: boolean
  canchas: number[] // ids de las canchas que usa (definen el cupo)
  cupos: number
  ocupados: number
}

export interface FranjaAdmin {
  id: number
  sede_id: number
  sede: string
  categoria_id: number
  categoria: string
  hora_inicio: string
  hora_fin: string
  activa: boolean
  horarios: HorarioAdmin[]
}

export interface CambioFranja {
  activa?: boolean
  hora_inicio?: string
  hora_fin?: string
}

export interface NuevaFranja {
  sede_id: number
  categoria_id: number
  hora_inicio: string
  hora_fin: string
  canchas: number[]
}

export interface CategoriaEntrada {
  nombre: string
  edad_min: number
  edad_max: number
  sexo: 'F' | 'M' | null // null = mixta
  edad_min_femenino: number | null // solo en mixtas: edad mínima de las mujeres
}

export interface Cancha {
  id: number
  sede_id: number
  nombre: string
  capacidad: number
  activa: boolean
}
