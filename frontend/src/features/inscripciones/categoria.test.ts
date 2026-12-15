import { describe, expect, it } from 'vitest'
import { categoriasPara, nombresCategorias, publicoCategoria } from './categoria'
import { ofertaSimulada } from './mocks/oferta'

const { categorias } = ofertaSimulada()
const NOCHE = 'Varones y damas mayores'
const nombres = (edad: number, sexo: 'F' | 'M') =>
  categoriasPara(categorias, edad, sexo).map((c) => c.nombre)

describe('categoriasPara', () => {
  it('de 6 a 11 años ofrece la mañana y la tarde (y a los varones, la noche)', () => {
    expect(nombres(7, 'M')).toEqual(['Niños 6–9', 'Niños 6–11', NOCHE])
    expect(nombres(11, 'F')).toEqual(['Niños 10–12', 'Niños 6–11'])
  })

  it('fuera de 6 a 11 años, la mañana (y a los varones, la noche)', () => {
    expect(nombres(12, 'F')).toEqual(['Niños 10–12'])
    expect(nombres(12, 'M')).toEqual(['Niños 10–12', NOCHE])
  })

  it('con 5 años aún no hay categoría', () => {
    expect(nombres(5, 'M')).toEqual([])
  })

  it('en 13–17, señoritas en el día y varones en la noche', () => {
    expect(nombres(14, 'F')).toEqual(['Señoritas 13–17'])
    expect(nombres(14, 'M')).toEqual([NOCHE])
  })

  it('las damas entran a la noche desde los 18', () => {
    expect(nombres(17, 'F')).toEqual(['Señoritas 13–17'])
    expect(nombres(18, 'F')).toEqual([NOCHE])
    expect(nombres(18, 'M')).toEqual([NOCHE])
  })

  it('une los nombres para mostrarlos', () => {
    expect(nombresCategorias(categoriasPara(categorias, 7, 'F'))).toBe('Niños 6–9 o Niños 6–11')
  })
})

describe('publicoCategoria', () => {
  it('describe la mixta con edad mínima para mujeres y nada en las demás', () => {
    const noche = categorias.find((c) => c.nombre === NOCHE)!
    expect(publicoCategoria(noche, categorias)).toBe(
      'Varones (todas las edades) y damas desde 18 años',
    )
    expect(publicoCategoria(categorias[0], categorias)).toBeNull()
  })
})
