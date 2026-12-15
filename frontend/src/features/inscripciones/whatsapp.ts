/** Enlace de WhatsApp (wa.me) con el mensaje ya escrito. `numero`: código de país y dígitos. */
export function enlaceWhatsapp(numero: string, mensaje: string): string {
  return `https://wa.me/${numero}?text=${encodeURIComponent(mensaje)}`
}
