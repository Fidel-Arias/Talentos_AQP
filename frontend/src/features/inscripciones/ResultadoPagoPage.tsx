import { Link, useParams, useSearchParams } from 'react-router'
import { useMisInscripciones } from './api'
import BotonComprobante from './BotonComprobante'
import { tieneComprobante } from './estados'

// Páginas de retorno de Mercado Pago Checkout Pro (back_urls): exito | pendiente | error (VG-9).
const TEXTOS: Record<string, string> = {
  exito: 'Pago recibido. Estamos confirmando tu matrícula.',
  pendiente: 'Tu pago está pendiente de confirmación.',
  error: 'El pago no se completó. Puedes intentarlo de nuevo.',
}

export default function ResultadoPagoPage() {
  const { resultado = 'error' } = useParams()
  const [params] = useSearchParams()
  const referencia = params.get('external_reference')
  const { data: inscripciones } = useMisInscripciones()

  // external_reference identifica la inscripción (su código o su id, según lo defina VG-9).
  const inscripcion = referencia
    ? inscripciones?.find((i) => i.codigo === referencia || String(i.id) === referencia)
    : undefined
  const ofrecerComprobante =
    resultado !== 'error' && inscripcion !== undefined && tieneComprobante(inscripcion)

  return (
    <section>
      <h1>Resultado del pago</h1>
      <p>{TEXTOS[resultado] ?? TEXTOS.error}</p>
      {inscripcion && <p>Código de inscripción: {inscripcion.codigo}</p>}
      {ofrecerComprobante && <BotonComprobante inscripcion={inscripcion} />}
      <p>
        <Link to="/mis-inscripciones">Ver mis inscripciones</Link>
      </p>
    </section>
  )
}
