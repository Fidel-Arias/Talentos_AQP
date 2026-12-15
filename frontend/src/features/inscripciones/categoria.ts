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
 * Pueden ser varias: a los 7 años, "Niños 6–9" (mañana) y "Niños 6–11" (tarde).
 */
export function categoriasPara(categorias: Categoria[], edad: number, sexo: Sexo): Categoria[] {
  return categorias.filter((c) => admite(c, edad, sexo))
}

/** Misma regla que admite() del backend (la que vale al inscribir). */
export function admite(c: Categoria, edad: number, sexo: Sexo): boolean {
  if (edad < c.edad_min || edad > c.edad_max) return false
  if (c.sexo !== null && c.sexo !== sexo) return false
  return sexo !== 'F' || c.edad_min_femenino === null || edad >= c.edad_min_femenino
}

/** La edad más chica que acepta la academia: la de su categoría más chica. */
export function edadMinimaAcademia(categorias: Categoria[]): number {
  return Math.min(...categorias.map((c) => c.edad_min))
}

/**
 * Quiénes entran en una categoría mixta con otra edad mínima para las mujeres, p. ej.
 * "Varones (todas las edades) y damas desde 18 años". null en las demás categorías.
 */
export function publicoCategoria(c: Categoria, categorias: Categoria[]): string | null {
  if (c.sexo !== null || c.edad_min_femenino === null) return null
  const varones =
    c.edad_min <= edadMinimaAcademia(categorias) ? 'todas las edades' : `desde ${c.edad_min} años`
  return `Varones (${varones}) y damas desde ${c.edad_min_femenino} años`
}

/** Los textos de publicoCategoria() de las categorías que lo tienen. */
export function publicosCategorias(elegidas: Categoria[], categorias: Categoria[]): string[] {
  return elegidas.flatMap((c) => publicoCategoria(c, categorias) ?? [])
}

/** "Niños 6–9" o "Niños 6–9 o Niños 6–11". */
export function nombresCategorias(categorias: Categoria[]): string {
  return categorias.map((c) => c.nombre).join(' o ')
}
