// Formatos de la interfaz (docs/inscripciones/04-diseno-interfaces.md §1).

const soles = new Intl.NumberFormat('es-PE', { minimumFractionDigits: 2, maximumFractionDigits: 2 })

/** 17000 → "S/ 170.00" */
export function formatoSoles(centimos: number): string {
  return `S/ ${soles.format(centimos / 100)}`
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
