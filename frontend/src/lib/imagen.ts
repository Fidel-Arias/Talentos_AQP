/** Lado mayor y calidad de la captura antes de subirla: el servidor la vuelve a reducir. */
const LADO_MAXIMO = 1600
const CALIDAD = 0.85

/**
 * Reduce la foto en el navegador para que suba rápido con datos móviles (cambio C-17).
 * Si el navegador no puede (por ejemplo, un formato que no sabe dibujar), sube la original:
 * el servidor la valida igual.
 */
export async function comprimirImagen(archivo: File): Promise<Blob> {
  try {
    const mapa = await createImageBitmap(archivo)
    const escala = Math.min(1, LADO_MAXIMO / Math.max(mapa.width, mapa.height))
    const lienzo = document.createElement('canvas')
    lienzo.width = Math.round(mapa.width * escala)
    lienzo.height = Math.round(mapa.height * escala)
    const contexto = lienzo.getContext('2d')
    if (!contexto) return archivo
    contexto.drawImage(mapa, 0, 0, lienzo.width, lienzo.height)
    mapa.close()
    const reducida = await new Promise<Blob | null>((listo) =>
      lienzo.toBlob(listo, 'image/jpeg', CALIDAD),
    )
    return reducida && reducida.size < archivo.size ? reducida : archivo
  } catch {
    return archivo
  }
}
