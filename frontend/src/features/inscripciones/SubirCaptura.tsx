import { useEffect, useState, type FormEvent } from 'react'
import { formatoFechaHora } from '../../lib/formato'
import { comprimirImagen } from '../../lib/imagen'
import { useSubirCaptura } from './api'
import { errorInscripcion } from './errores'
import type { CapturaPago, Inscripcion } from './tipos'

// Cambio C-17: la familia sube aquí la captura del Yape o de la transferencia, en vez de
// enviarla por WhatsApp. La academia la ve en el panel y registra el pago como siempre.

const MAXIMO_CAPTURAS = 3
const TIPOS = 'image/jpeg,image/png,image/webp'

/** URL local para ver la foto antes de enviarla. Sin soporte (o en pruebas), sin vista previa. */
function vistaPrevia(archivo: File): string | null {
  try {
    return URL.createObjectURL(archivo)
  } catch {
    return null
  }
}

/** Elegir la captura (cámara o galería), verla y enviarla. */
export default function SubirCaptura({
  inscripcion,
  onSubida,
}: {
  inscripcion: Inscripcion
  /** Se llama cuando el servidor confirma la captura. */
  onSubida?: () => void
}) {
  const subir = useSubirCaptura()
  const [archivo, setArchivo] = useState<File | null>(null)
  const [vista, setVista] = useState<string | null>(null)
  // Lo que confirmó el servidor en esta visita; si no, lo que ya traía la inscripción.
  const [confirmadas, setConfirmadas] = useState<CapturaPago[] | null>(null)

  useEffect(
    () => () => {
      if (vista) URL.revokeObjectURL(vista)
    },
    [vista],
  )

  const capturas = confirmadas ?? inscripcion.capturas ?? []
  const ultima = capturas.at(-1)
  const puedeSubir = capturas.length < MAXIMO_CAPTURAS

  function elegir(elegido: File | null) {
    subir.reset()
    setArchivo(elegido)
    setVista(elegido ? vistaPrevia(elegido) : null)
  }

  async function enviar(evento: FormEvent) {
    evento.preventDefault()
    if (!archivo) return
    const reducida = await comprimirImagen(archivo)
    subir.mutate(
      { id: inscripcion.id, archivo: reducida },
      {
        onSuccess: (actualizada) => {
          setConfirmadas(actualizada.capturas)
          elegir(null)
          onSubida?.()
        },
      },
    )
  }

  return (
    <section className="subir-captura" aria-label="Captura del pago">
      <h4>¿Ya pagaste? Sube la captura</h4>
      {ultima && (
        <p className="nota exito" role="status">
          ✔ Captura enviada el {formatoFechaHora(ultima.subida_en)}. La academia confirmará tu pago
          y verás tu matrícula en Mis inscripciones.
        </p>
      )}
      {puedeSubir && (
        <form onSubmit={(e) => void enviar(e)}>
          <label className="boton boton-secundario boton-archivo">
            {ultima ? 'Subir otra captura' : 'Elegir captura'}
            <input
              type="file"
              accept={TIPOS}
              className="entrada-archivo"
              onChange={(e) => elegir(e.target.files?.[0] ?? null)}
            />
          </label>
          {archivo && (
            <>
              {vista && (
                <img src={vista} alt="Vista previa de la captura" className="captura-vista" />
              )}
              <button type="submit" className="boton" disabled={subir.isPending}>
                {subir.isPending ? 'Enviando…' : 'Enviar captura'}
              </button>
            </>
          )}
        </form>
      )}
      {subir.isError && (
        <p role="alert" className="error">
          {errorInscripcion(subir.error).mensaje}
        </p>
      )}
    </section>
  )
}
