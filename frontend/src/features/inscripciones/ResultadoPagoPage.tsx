import { Link, useParams, useSearchParams } from 'react-router'

// Páginas de retorno de Mercado Pago Checkout Pro (back_urls): exito | pendiente | error (VG-9).
const TEXTOS: Record<string, string> = {
  exito: 'Pago recibido. Estamos confirmando tu matrícula.',
  pendiente: 'Tu pago está pendiente de confirmación.',
  error: 'El pago no se completó. Puedes intentarlo de nuevo.',
}

export default function ResultadoPagoPage() {
  const { resultado = 'error' } = useParams()
  const [params] = useSearchParams()
  const codigo = params.get('external_reference')

  return (
    <section>
      <h1>Resultado del pago</h1>
      <p>{TEXTOS[resultado] ?? TEXTOS.error}</p>
      {codigo && <p>Código de inscripción: {codigo}</p>}
      <p>
        <Link to="/mis-inscripciones">Ver mis inscripciones</Link>
      </p>
    </section>
  )
}
