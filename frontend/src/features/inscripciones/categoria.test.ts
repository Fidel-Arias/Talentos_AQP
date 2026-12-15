import { describe, expect, it } from 'vitest'
import { categoriasPara, nombresCategorias } from './categoria'
import { ofertaSimulada } from './mocks/oferta'

const { categorias } = ofertaSimulada()
const nombres = (edad: number, sexo: 'F' | 'M') =>
  categoriasPara(categorias, edad, sexo).map((c) => c.nombre)

describe('categoriasPara', () => {
  it('de 6 a 11 años ofrece la mañana y la tarde', () => {
    expect(nombres(7, 'M')).toEqual(['Niños 6–9', 'Niños 6–11'])
    expect(nombres(11, 'F')).toEqual(['Niños 10–12', 'Niños 6–11'])
  })

  it('fuera de 6 a 11 años, solo la mañana', () => {
    expect(nombres(12, 'F')).toEqual(['Niños 10–12'])
  })

  it('con 5 años aún no hay categoría', () => {
    expect(nombres(5, 'M')).toEqual([])
  })

  it('en 13–17 solo hay señoritas', () => {
    expect(nombres(14, 'F')).toEqual(['Señoritas 13–17'])
    expect(nombres(14, 'M')).toEqual([])
  })

  it('une los nombres para mostrarlos', () => {
    expect(nombresCategorias(categoriasPara(categorias, 7, 'M'))).toBe('Niños 6–9 o Niños 6–11')
  })
})
