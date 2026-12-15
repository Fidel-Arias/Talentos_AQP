import { useEffect, useState } from 'react'

// Número con botón "Copiar": la familia pega el Yape, la cuenta o el código sin errores
// de tipeo. Si el navegador no deja copiar, el número sigue a la vista para escribirlo.

export default function Copiable({
  texto,
  nombre,
  visible = texto,
  className = '',
}: {
  /** Lo que se copia al portapapeles. */
  texto: string
  nombre: string
  /** Lo que se ve, si conviene darle otro formato (p. ej. "999 888 777" copia "999888777"). */
  visible?: string
  className?: string
}) {
  const [copiado, setCopiado] = useState(false)

  useEffect(() => {
    if (!copiado) return
    const t = window.setTimeout(() => setCopiado(false), 2000)
    return () => window.clearTimeout(t)
  }, [copiado])

  async function copiar() {
    try {
      await navigator.clipboard.writeText(texto)
      setCopiado(true)
    } catch {
      // Sin permiso para el portapapeles: no hay nada más que hacer.
    }
  }

  return (
    <span className={`copiable ${className}`.trim()}>
      <span>{visible}</span>
      <button
        type="button"
        className="boton-copiar"
        data-copiado={copiado}
        onClick={() => void copiar()}
        aria-label={copiado ? `${nombre} copiado` : `Copiar ${nombre}`}
      >
        {copiado ? 'Copiado' : 'Copiar'}
      </button>
    </span>
  )
}
