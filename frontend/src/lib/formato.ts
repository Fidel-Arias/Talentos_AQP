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
