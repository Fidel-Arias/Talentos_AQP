// Formatos de la interfaz (docs/inscripciones/04-diseno-interfaces.md §1).

const soles = new Intl.NumberFormat('es-PE', { minimumFractionDigits: 2, maximumFractionDigits: 2 })

/** 17000 → "S/ 170.00" */
export function formatoSoles(centimos: number): string {
  return `S/ ${soles.format(centimos / 100)}`
}

/** "200", "200.5" o "200.50" → 20050. null si no es un monto válido (máximo 2 decimales). */
export function solesACentimos(texto: string): number | null {
  const limpio = texto
    .trim()
    .replace(/^S\/\s*/i, '')
    .replace(',', '.')
  const partes = /^(\d{1,7})(?:\.(\d{1,2}))?$/.exec(limpio)
  if (!partes) return null
  return Number(partes[1]) * 100 + Number((partes[2] ?? '').padEnd(2, '0'))
}

/** "2027-03-01" → "lun 1 mar 2027" (sin desfase de zona horaria). */
export function formatoFecha(isoFecha: string): string {
  const [anio, mes, dia] = isoFecha.slice(0, 10).split('-').map(Number)
  const fecha = new Date(Date.UTC(anio, mes - 1, dia))
  return new Intl.DateTimeFormat('es-PE', {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    timeZone: 'UTC',
  })
    .format(fecha)
    .replace(/[.,]/g, '')
}

/** Rango horario "08:00–09:30". */
export const rangoHoras = (inicio: string, fin: string) => `${inicio}–${fin}`

/** Fecha de hoy en Lima, "AAAA-MM-DD" (para los campos de fecha). */
export function hoyEnLima(): string {
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Lima' }).format(new Date())
}

const plural = (n: number, singular: string, plural: string) =>
  `${n} ${n === 1 ? singular : plural}`

/** 30 → "30 minutos"; 60 → "1 hora"; 90 → "1 hora y 30 minutos"; 1440 → "24 horas". */
export function formatoDuracion(minutos: number): string {
  const horas = Math.floor(minutos / 60)
  const resto = minutos % 60
  if (horas === 0) return plural(resto, 'minuto', 'minutos')
  const texto = plural(horas, 'hora', 'horas')
  return resto === 0 ? texto : `${texto} y ${plural(resto, 'minuto', 'minutos')}`
}

const dos = (n: number) => String(n).padStart(2, '0')

/**
 * Tiempo restante en pantalla y en ISO 8601 (para `<time dateTime>`): "mm:ss" por debajo de
 * una hora y "hh:mm:ss" desde una hora.
 */
export function relojDeCuenta(segundos: number): { texto: string; iso: string } {
  const horas = Math.floor(segundos / 3600)
  const minutos = Math.floor((segundos % 3600) / 60)
  const seg = segundos % 60
  if (horas === 0) return { texto: `${dos(minutos)}:${dos(seg)}`, iso: `PT${minutos}M${seg}S` }
  return {
    texto: `${dos(horas)}:${dos(minutos)}:${dos(seg)}`,
    iso: `PT${horas}H${minutos}M${seg}S`,
  }
}

/** Instante ISO → "lun 1 mar 2027, 10:30" en hora de Lima. */
export function formatoFechaHora(isoInstante: string): string {
  const partes = Object.fromEntries(
    new Intl.DateTimeFormat('en-CA', {
      timeZone: 'America/Lima',
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      hourCycle: 'h23',
    })
      .formatToParts(new Date(isoInstante))
      .map((p) => [p.type, p.value]),
  )
  return `${formatoFecha(`${partes.year}-${partes.month}-${partes.day}`)}, ${partes.hour}:${partes.minute}`
}

/** "Lunes, miércoles y viernes" → "Lun-Mié-Vie" */
export function diasCortos(nombre: string): string {
  return nombre
    .replace(' y ', ', ')
    .split(', ')
    .map((d) => d.charAt(0).toUpperCase() + d.slice(1, 3))
    .join('-')
}
