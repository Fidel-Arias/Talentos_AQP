import { useState } from 'react'
import { ErrorApi } from '../../api/client'
import { inscripcionesApi } from './api'
import type { Inscripcion } from './tipos'

// VG-10: comprobante de matrícula en PDF (reemplaza al carnet digital en la Entrega 1).
// Se pide con el token de sesión (no basta un enlace) y se guarda como archivo.

function guardarArchivo(archivo: Blob, nombre: string) {
  const url = URL.createObjectURL(archivo)
  const enlace = document.createElement('a')
  enlace.href = url
  enlace.download = nombre
  document.body.append(enlace)
  enlace.click()
  enlace.remove()
  // Se libera después: algunos navegadores móviles leen la URL tras el clic.
  setTimeout(() => URL.revokeObjectURL(url), 60_000)
}

export default function BotonComprobante({ inscripcion }: { inscripcion: Inscripcion }) {
  const [descargando, setDescargando] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function descargar() {
    setDescargando(true)
    setError(null)
    try {
      const pdf = await inscripcionesApi.descargarComprobante(inscripcion.id)
      guardarArchivo(pdf, `comprobante-${inscripcion.codigo}.pdf`)
    } catch (e) {
      setError(
        e instanceof ErrorApi && e.status !== 500
          ? e.message
          : 'No pudimos descargar el comprobante. Inténtalo de nuevo.',
      )
    } finally {
      setDescargando(false)
    }
  }

  return (
    <div className="comprobante">
      <button
        type="button"
        className="boton boton-secundario"
        onClick={() => void descargar()}
        disabled={descargando}
      >
        {descargando ? 'Descargando…' : 'Descargar comprobante'}
      </button>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
    </div>
  )
}
