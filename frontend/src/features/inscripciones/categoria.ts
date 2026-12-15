import type { Categoria, Sexo } from './tipos'

/** Edad cumplida a la fecha de corte (fechas ISO "AAAA-MM-DD"). */
export function edadAFecha(fechaNacimiento: string, fechaCorte: string): number {
  const [an, mn, dn] = fechaNacimiento.split('-').map(Number)
  const [ac, mc, dc] = fechaCorte.split('-').map(Number)
  const cumplioEsteAnio = mc > mn || (mc === mn && dc >= dn)
  return ac - an - (cumplioEsteAnio ? 0 : 1)
}

/**
 * La edad (y el sexo, en señoritas) definen las categorías; el apoderado no las elige.
 * Pueden ser varias: a los 7 años, "Niños 5–9" (mañana) y "Niños 6–11" (tarde).
 */
export function categoriasPara(categorias: Categoria[], edad: number, sexo: Sexo): Categoria[] {
  return categorias.filter(
    (c) => edad >= c.edad_min && edad <= c.edad_max && (c.sexo === null || c.sexo === sexo),
  )
}

/** "Niños 5–9" o "Niños 5–9 o Niños 6–11". */
export function nombresCategorias(categorias: Categoria[]): string {
  return categorias.map((c) => c.nombre).join(' o ')
}
