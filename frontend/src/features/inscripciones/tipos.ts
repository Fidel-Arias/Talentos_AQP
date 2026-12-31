// Tipos del contrato de la API de inscripciones (/api/v1/inscripciones).
// Sale de docs/inscripciones/02-diseno-solucion.md §5 y del diseño de datos v0.2.
// El backend lo implementa en VG-8. Si al implementarlo cambia algo, se ajusta aquí.
// Montos en céntimos (INTEGER) y horas "HH:MM" en hora de Lima.

export type Sexo = 'F' | 'M'
export type Turno = 'manana' | 'tarde' | 'noche'

export interface Periodo {
  nombre: string // "2027"
  fecha_inicio_clases: string // ISO date
  fecha_corte_edad: string // ISO date: la edad se calcula a esta fecha
  minutos_reserva: number
  inscripciones_abiertas: boolean
}

/** Precios vigentes. null = aún no definido por la academia. */
export interface Tarifas {
  matricula: number
  mensual: number
  semestral: number | null
  anual: number | null
  uniforme: number | null
}

export interface Sede {
  id: number
  nombre: string
  direccion: string | null
}

export interface Categoria {
  id: number
  nombre: string
  edad_min: number
  edad_max: number
  sexo: Sexo | null // null = mixta
  /** Solo en mixtas: edad mínima de las mujeres (noche: damas desde 18). null = edad_min. */
  edad_min_femenino: number | null
}

export interface Nivel {
  id: number
  nombre: string
  orden: number
  dias: { codigo: string; nombre: string } // "MJS", "Martes, jueves y sábado"
}

export interface Franja {
  id: number
  sede_id: number
  categoria_id: number
  hora_inicio: string // "08:00"
  hora_fin: string
  turno: Turno
  cupos_libres: number // de toda la franja
  /** Grupos de días de la franja. El nivel elegido decide cuál le toca y su cupo. */
  horarios: HorarioFranja[]
}

export interface HorarioFranja {
  id: number
  dias: { codigo: string; nombre: string }
  cupos_libres: number
}

/** GET /inscripciones/oferta (público). */
export interface Oferta {
  periodo: Periodo
  tarifas: Tarifas
  sedes: Sede[]
  categorias: Categoria[]
  niveles: Nivel[]
  franjas: Franja[]
}

// --- Inscripción (VG-7) -------------------------------------------------------

export type Plan = 'mensual' | 'semestral' | 'anual'
export type Parentesco = 'madre' | 'padre' | 'tutor' | 'titular' // titular: el propio alumno adulto
export type EstadoInscripcion =
  'pendiente_pago' | 'pendiente_examen' | 'matriculada' | 'vencida' | 'en_revision' | 'anulada'

/** GET /inscripciones/oferta/sugerencias?fecha_nacimiento&sexo (público). */
export interface Sugerencias {
  edad: number // a la fecha de corte del periodo
  categorias: Categoria[] // todas las que admiten esa edad y sexo; vacía = ninguna
  franjas: Franja[] // compatibles y con cupo
}

export interface AlumnoNuevo {
  nombres: string
  apellidos: string
  dni: string // 8 dígitos
  fecha_nacimiento: string // ISO date
  sexo: Sexo
}

export const TALLAS_UNIFORME = ['12', '14', '16', 'S', 'M', 'L', 'XL'] as const
export type TallaUniforme = (typeof TALLAS_UNIFORME)[number]

/** Cuerpo de POST /inscripciones (diseño de la solución §5). */
export interface NuevaInscripcion {
  alumno: AlumnoNuevo
  franja_id: number
  nivel_id: number
  plan: Plan
  talla_uniforme: TallaUniforme | null // null = ya tiene uniforme
  consentimiento: {
    parentesco: Parentesco
    declara_representacion: true
    version: string
  }
}

/** Respuesta de POST /inscripciones (201), GET /inscripciones y GET /inscripciones/{id}. */
/** Captura del pago subida por el apoderado (cambio C-17), sin la imagen. */
export interface CapturaPago {
  id: number
  subida_en: string // ISO datetime
  /** Solo para el admin: la misma imagen está en otra inscripción. */
  repetida: boolean
}

export interface Inscripcion {
  id: number
  codigo: string // "INS-0123", para el mensaje del Yape directo
  periodo: string
  alumno: { nombres: string | null; apellidos: string | null; dni_enmascarado: string | null }
  sede: string
  categoria: string
  hora_inicio: string
  hora_fin: string
  plan: Plan
  estado: EstadoInscripcion
  nivel: string | null
  dias: string | null // "Martes, jueves y sábado" cuando ya tiene horario
  monto_matricula_centimos: number
  monto_plan_centimos: number
  monto_uniforme_centimos: number // 0 = no compró uniforme
  talla_uniforme: TallaUniforme | null
  monto_total_centimos: number // lo calcula el servidor
  fecha_inicio: string // primer día; para alumnos nuevos, el del examen
  reserva_expira_en: string // ISO datetime
  motivo_anulacion: string | null
  capturas: CapturaPago[]
}

/** POST /inscripciones/{id}/pagos (201) → preferencia de Checkout Pro (VG-9). */
export interface PreferenciaPago {
  init_point: string
}

/** GET /inscripciones/sitio (público): contacto y formas de pago que ofrece el sitio. */
export interface Sitio {
  /** Código de país y número, solo dígitos; null si la academia no configuró contacto. */
  whatsapp: string | null
  pago_en_linea: boolean
  /** Hay Yape, cuenta o CCI configurados para pagar a mano. */
  pago_manual: boolean
}

/** GET /inscripciones/pago-manual: a dónde yapear o transferir (RF-11). null = no configurado. */
export interface DatosPagoManual {
  titular: string | null
  yape: string | null
  banco: string | null
  cuenta: string | null
  cci: string | null
  /** true solo con Mercado Pago configurado del todo en el servidor (token y secreto del webhook). */
  pago_en_linea: boolean
}
