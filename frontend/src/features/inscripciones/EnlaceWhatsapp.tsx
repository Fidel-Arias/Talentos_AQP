import { useSitio } from './api'
import { enlaceWhatsapp } from './whatsapp'

// Enlace a WhatsApp de la academia con el mensaje ya escrito. El número sale del servidor
// (GET /inscripciones/sitio): sin número, o mientras carga o si falla, no se muestra nada y
// la página queda como si el contacto no existiera.
// El mensaje nunca debe llevar el nombre ni el DNI del menor: solo el código de inscripción.

export default function EnlaceWhatsapp({
  mensaje,
  etiqueta = 'Escribir por WhatsApp',
  className = 'boton boton-secundario',
}: {
  mensaje: string
  etiqueta?: string
  className?: string
}) {
  const { data } = useSitio()
  if (!data?.whatsapp) return null
  return (
    <a
      href={enlaceWhatsapp(data.whatsapp, mensaje)}
      target="_blank"
      rel="noopener noreferrer"
      className={`enlace-whatsapp ${className}`}
    >
      {etiqueta}
    </a>
  )
}
