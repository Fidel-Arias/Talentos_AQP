import type { Categoria, Sexo } from './tipos'

/** Edad cumplida a la fecha de corte (fechas ISO "AAAA-MM-DD"). */
export function edadAFecha(fechaNacimiento: string, fechaCorte: string): number {
  const [an, mn, dn] = fechaNacimiento.split('-').map(Number)
  const [ac, mc, dc] = fechaCorte.split('-').map(Number)
  const cumplioEsteAnio = mc > mn || (mc === mn && dc >= dn)
  return ac - an - (cumplioEsteAnio ? 0 : 1)
}

/** La edad (y el sexo, en señoritas) definen la categoría. El apoderado no la elige. */
export function categoriaPara(categorias: Categoria[], edad: number, sexo: Sexo): Categoria | null {
  return (
    categorias.find(
      (c) => edad >= c.edad_min && edad <= c.edad_max && (c.sexo === null || c.sexo === sexo),
    ) ?? null
  )
}
