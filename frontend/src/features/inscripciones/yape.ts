// Imágenes de Yape que la academia coloca en src/assets/yape/ (ver LEEME.md allí).
// import.meta.glob solo incluye los archivos que existen: sin QR o sin logo no hay petición,
// ni error de compilación, ni error en consola. Vite les pone un nombre con huella, así que
// cambiar la imagen nunca deja una versión vieja en caché. No usar public/: el servidor
// guarda las imágenes 7 días y, si el archivo falta, responde con index.html.

const qrs = import.meta.glob<string>('../../assets/yape/qr.{png,jpg,jpeg,webp,svg}', {
  eager: true,
  query: '?url',
  import: 'default',
})

const logos = import.meta.glob<string>('../../assets/yape/logo.{png,webp,svg}', {
  eager: true,
  query: '?url',
  import: 'default',
})

/** URL del QR de la academia, o null si todavía no lo subió. */
export const URL_QR_YAPE: string | null = Object.values(qrs)[0] ?? null

/** URL del logo de Yape, o null si no hay: entonces se dibuja uno de reemplazo. */
export const URL_LOGO_YAPE: string | null = Object.values(logos)[0] ?? null

/** "999888777" → "999 888 777". Lo que no es un celular de 9 dígitos se deja como llegó. */
export function agruparNumero(numero: string): string {
  const digitos = numero.replace(/\D/g, '')
  return /^\d{9}$/.test(digitos) ? digitos.replace(/(\d{3})(?=\d)/g, '$1 ') : numero
}
