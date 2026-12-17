// API de inscripciones simulada (VITE_USAR_MOCKS=true), para trabajar sin el backend.
// Aplica las mismas reglas y errores que el contrato para poder probar el asistente:
// - DNI 00000000 → ALUMNO_YA_REGISTRADO.
// - Un DNI con inscripción activa → MATRICULA_DUPLICADA.
// - Adulto (18+) sin parentesco "titular", o menor con "titular" → CONSENTIMIENTO_NO_CORRESPONDE.
// - Franja sin cupos → CUPO_AGOTADO. Franja de otra categoría → CATEGORIA_INCOMPATIBLE.
// - "Pagar" (POST /inscripciones/{id}/pagos) vuelve a /pago/exito?external_reference=<id> como
//   si Checkout Pro hubiera aprobado el pago. Pagar dos veces → ESTADO_NO_PERMITE.
// - "Descargar comprobante" pide al backend el PDF de ejemplo (solo existe en desarrollo).
// - Por defecto se paga solo con Yape (pago_en_linea: false), como el servidor sin Mercado Pago.
//   Para probar el botón "Pagar" en desarrollo: VITE_MOCK_PAGO_EN_LINEA=true (los tests lo activan).
// El estado se guarda en sessionStorage para sobrevivir a la redirección del pago.
import { apiArchivo, ErrorApi } from '../../../api/client'
import { finDeHoyEnLima } from '../../../lib/formato'
import { categoriasPara, edadAFecha } from '../categoria'
import type { Inscripcion, Oferta, Plan } from '../tipos'
import type { InscripcionesApi } from '../api'
import { ofertaSimulada } from './oferta'

// Campos internos que la API real no expone.
type Interna = Inscripcion & { dni: string; franja_id: number; horario_id: number }

interface Estado {
  oferta: Oferta
  inscripciones: Interna[]
}

const PAGO_EN_LINEA = import.meta.env.VITE_MOCK_PAGO_EN_LINEA === 'true'
const MAYORIA_DE_EDAD = 18
const CLAVE = 'talentos:simulacion-inscripciones'
const ACTIVAS = new Set(['pendiente_pago', 'pendiente_examen', 'matriculada', 'en_revision'])
let estado: Estado | null = null

function leer(): Estado {
  if (estado) return estado
  try {
    const guardado = sessionStorage.getItem(CLAVE)
    if (guardado) estado = JSON.parse(guardado) as Estado
  } catch {
    // Sin almacenamiento: se empieza de cero.
  }
  estado ??= { oferta: ofertaSimulada(), inscripciones: [] }
  return estado
}

function guardar() {
  try {
    sessionStorage.setItem(CLAVE, JSON.stringify(estado))
  } catch {
    // Sin almacenamiento: el estado vive solo en memoria.
  }
}

/** Para los tests. */
export function reiniciarSimulacion() {
  estado = null
  try {
    sessionStorage.removeItem(CLAVE)
  } catch {
    // ignorar
  }
}

const esperar = () =>
  new Promise((resolver) => setTimeout(resolver, import.meta.env.MODE === 'test' ? 0 : 300))

const error = (status: number, codigo: string, mensaje: string) =>
  new ErrorApi(status, { codigo, mensaje })

function vencerReservas(e: Estado) {
  const ahora = Date.now()
  for (const i of e.inscripciones) {
    if (i.estado === 'pendiente_pago' && Date.parse(i.reserva_expira_en) <= ahora) {
      i.estado = 'vencida'
      const franja = e.oferta.franjas.find((f) => f.id === i.franja_id)
      if (franja) franja.cupos_libres += 1
      const horario = franja?.horarios.find((h) => h.id === i.horario_id)
      if (horario) horario.cupos_libres += 1
    }
  }
}

const publica = ({
  dni: _dni,
  franja_id: _franja,
  horario_id: _horario,
  ...inscripcion
}: Interna): Inscripcion => inscripcion

export const apiSimulada: InscripcionesApi = {
  async obtenerOferta() {
    await esperar()
    const e = leer()
    vencerReservas(e)
    return structuredClone(e.oferta)
  },

  async obtenerSugerencias(fechaNacimiento, sexo) {
    await esperar()
    const { oferta } = leer()
    const edad = edadAFecha(fechaNacimiento, oferta.periodo.fecha_corte_edad)
    const categorias = categoriasPara(oferta.categorias, edad, sexo)
    const ids = new Set(categorias.map((c) => c.id))
    const franjas = oferta.franjas.filter((f) => ids.has(f.categoria_id) && f.cupos_libres > 0)
    return structuredClone({ edad, categorias, franjas })
  },

  async crearInscripcion(datos) {
    await esperar()
    const e = leer()
    vencerReservas(e)
    const { oferta } = e
    const { alumno } = datos

    const adulto =
      edadAFecha(alumno.fecha_nacimiento, oferta.periodo.fecha_corte_edad) >= MAYORIA_DE_EDAD
    if (adulto !== (datos.consentimiento.parentesco === 'titular')) {
      throw error(
        422,
        'CONSENTIMIENTO_NO_CORRESPONDE',
        'El consentimiento no corresponde a la edad del alumno.',
      )
    }
    if (alumno.dni === '00000000') {
      throw error(
        409,
        'ALUMNO_YA_REGISTRADO',
        'No pudimos registrar este DNI. Comunícate con la academia.',
      )
    }
    if (e.inscripciones.some((i) => i.dni === alumno.dni && ACTIVAS.has(i.estado))) {
      throw error(
        409,
        'MATRICULA_DUPLICADA',
        'El alumno ya tiene una matrícula vigente en este periodo.',
      )
    }
    const franja = oferta.franjas.find((f) => f.id === datos.franja_id)
    const edad = edadAFecha(alumno.fecha_nacimiento, oferta.periodo.fecha_corte_edad)
    const categoria = categoriasPara(oferta.categorias, edad, alumno.sexo).find(
      (c) => c.id === franja?.categoria_id,
    )
    if (!franja || !categoria) {
      throw error(
        422,
        'CATEGORIA_INCOMPATIBLE',
        'La franja elegida no corresponde a la categoría del alumno.',
      )
    }
    const nivel = oferta.niveles.find((n) => n.id === datos.nivel_id)
    const horario = franja.horarios.find((h) => h.dias.codigo === nivel?.dias.codigo)
    if (!nivel || !horario) {
      throw error(
        422,
        'NIVEL_SIN_HORARIO',
        'Ese nivel no entrena en la franja elegida. Elige otro nivel u otra franja.',
      )
    }
    if (franja.cupos_libres <= 0 || horario.cupos_libres <= 0) {
      throw error(409, 'CUPO_AGOTADO', 'Ya no hay cupos para ese nivel en la franja elegida.')
    }
    const montoPlan = oferta.tarifas[datos.plan as Plan]
    if (montoPlan === null) {
      throw error(422, 'PLAN_SIN_PRECIO', 'El plan elegido aún no tiene precio.')
    }
    const montoUniforme = datos.talla_uniforme ? oferta.tarifas.uniforme : 0
    if (montoUniforme === null) {
      throw error(422, 'UNIFORME_SIN_PRECIO', 'El uniforme aún no tiene precio.')
    }

    franja.cupos_libres -= 1
    horario.cupos_libres -= 1
    const id = e.inscripciones.length + 1
    const inscripcion = {
      id,
      dni: alumno.dni,
      franja_id: franja.id,
      horario_id: horario.id,
      codigo: `INS-${String(id).padStart(4, '0')}`,
      periodo: oferta.periodo.nombre,
      alumno: {
        nombres: alumno.nombres,
        apellidos: alumno.apellidos,
        dni_enmascarado: `${alumno.dni[0]}•••••${alumno.dni.slice(-2)}`,
      },
      sede: oferta.sedes.find((s) => s.id === franja.sede_id)?.nombre ?? '',
      categoria: categoria.nombre,
      hora_inicio: franja.hora_inicio,
      hora_fin: franja.hora_fin,
      plan: datos.plan,
      estado: 'pendiente_pago' as const,
      nivel: nivel.nombre,
      dias: nivel.dias.nombre,
      monto_matricula_centimos: oferta.tarifas.matricula,
      monto_plan_centimos: montoPlan,
      monto_uniforme_centimos: montoUniforme,
      talla_uniforme: datos.talla_uniforme,
      monto_total_centimos: oferta.tarifas.matricula + montoPlan + montoUniforme,
      fecha_inicio: oferta.periodo.fecha_inicio_clases,
      reserva_expira_en: finDeHoyEnLima(),
      motivo_anulacion: null,
      capturas: [],
    }
    e.inscripciones.push(inscripcion)
    guardar()
    return structuredClone(publica(inscripcion))
  },

  async listarInscripciones() {
    await esperar()
    const e = leer()
    vencerReservas(e)
    return e.inscripciones.map((i) => structuredClone(publica(i))).reverse()
  },

  async iniciarPago(id) {
    await esperar()
    const e = leer()
    vencerReservas(e)
    const inscripcion = e.inscripciones.find((i) => i.id === id)
    if (!inscripcion) throw error(404, 'NO_ENCONTRADO', 'La inscripción no existe.')
    if (inscripcion.estado === 'vencida') {
      throw error(410, 'RESERVA_VENCIDA', 'La reserva de cupo venció. Vuelve a inscribirte.')
    }
    if (inscripcion.estado !== 'pendiente_pago') {
      throw error(409, 'ESTADO_NO_PERMITE', 'La inscripción ya no admite un pago.')
    }
    // Simula que Mercado Pago aprobó el pago y que el webhook ya llegó (en el backend real la
    // confirmación puede tardar unos segundos tras volver a /pago/exito).
    inscripcion.estado = 'pendiente_examen'
    guardar()
    return { init_point: `/pago/exito?external_reference=${id}` }
  },

  async verificarPago(id) {
    await esperar()
    const e = leer()
    vencerReservas(e)
    const inscripcion = e.inscripciones.find((i) => i.id === id)
    if (!inscripcion) throw error(404, 'NO_ENCONTRADO', 'La inscripción no existe.')
    // Sin Mercado Pago de verdad: iniciarPago ya confirma la inscripción en la simulación.
    return structuredClone(publica(inscripcion))
  },

  async subirCaptura(id) {
    await esperar()
    const e = leer()
    vencerReservas(e)
    const inscripcion = e.inscripciones.find((i) => i.id === id)
    if (!inscripcion) throw error(404, 'NO_ENCONTRADO', 'La inscripción no existe.')
    if (inscripcion.estado !== 'pendiente_pago' && inscripcion.estado !== 'vencida') {
      throw error(409, 'ESTADO_NO_PERMITE', 'La inscripción ya tiene su pago registrado.')
    }
    inscripcion.capturas ??= []
    if (inscripcion.capturas.length >= 3) {
      throw error(409, 'LIMITE_CAPTURAS', 'Ya subiste 3 capturas para esta inscripción.')
    }
    if (inscripcion.capturas.length === 0 && inscripcion.estado === 'pendiente_pago') {
      const revision = Date.now() + e.oferta.periodo.minutos_reserva * 60_000
      inscripcion.reserva_expira_en = new Date(
        Math.max(Date.parse(inscripcion.reserva_expira_en), revision),
      ).toISOString()
    }
    inscripcion.capturas.push({
      id: inscripcion.capturas.length + 1,
      subida_en: new Date().toISOString(),
      repetida: false,
    })
    guardar()
    return structuredClone(publica(inscripcion))
  },

  descargarComprobante() {
    // Con datos de ejemplo: el backend real arma el PDF desde la inscripción.
    return apiArchivo('/inscripciones/comprobante/ejemplo')
  },

  async obtenerDatosPagoManual() {
    await esperar()
    // Datos ficticios: los reales solo viven en el .env de producción.
    return {
      titular: 'Academia de ejemplo',
      yape: '999888777',
      banco: null,
      cuenta: null,
      cci: null,
      pago_en_linea: PAGO_EN_LINEA,
    }
  },
  async obtenerSitio() {
    await esperar()
    // Número ficticio: el real solo vive en el .env de producción.
    return { whatsapp: '51999888777', pago_en_linea: PAGO_EN_LINEA, pago_manual: true }
  },
}
