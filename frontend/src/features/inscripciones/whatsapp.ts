/** Enlace de WhatsApp (wa.me) con el mensaje ya escrito. `numero`: código de país y dígitos. */
export function enlaceWhatsapp(numero: string, mensaje: string): string {
  return `https://wa.me/${numero}?text=${encodeURIComponent(mensaje)}`
}

/** Abre el chat directo en WhatsApp Web (solo computadora). */
export function enlaceWhatsappWeb(numero: string, mensaje: string): string {
  return `https://web.whatsapp.com/send?phone=${numero}&text=${encodeURIComponent(mensaje)}`
}
