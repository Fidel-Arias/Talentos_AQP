import { describe, expect, it } from 'vitest'
import { enlaceWhatsapp } from './whatsapp'

describe('enlaceWhatsapp', () => {
  it('arma el enlace wa.me con el mensaje codificado', () => {
    expect(enlaceWhatsapp('51900000000', 'Hola, ¿código INS-0007? S/ 210.00 & más')).toBe(
      'https://wa.me/51900000000?text=Hola%2C%20%C2%BFc%C3%B3digo%20INS-0007%3F%20S%2F%20210.00%20%26%20m%C3%A1s',
    )
  })

  it('codifica los saltos de línea', () => {
    expect(enlaceWhatsapp('51900000000', 'Hola\nGracias')).toBe(
      'https://wa.me/51900000000?text=Hola%0AGracias',
    )
  })
})
