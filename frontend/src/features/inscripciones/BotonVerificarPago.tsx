import { useVerificarPago } from './api'
import { errorInscripcion } from './errores'
import type { Inscripcion } from './tipos'

// Respaldo del webhook: si la familia ya pagó y la inscripción sigue pendiente, consulta a
// Mercado Pago el estado del pago (POST /inscripciones/{id}/pagos/verificar).

const AUN_SIN_PAGO =
  'Todavía no vemos tu pago en Mercado Pago. Si ya pagaste, espera unos minutos o escríbenos.'

export default function BotonVerificarPago({ inscripcion }: { inscripcion: Inscripcion }) {
  const verificar = useVerificarPago()
  const sigueSinPago =
    verificar.data !== undefined &&
    (verificar.data.estado === 'pendiente_pago' || verificar.data.estado === 'vencida')
  return (
    <div className="verificar-pago">
      <button
        type="button"
        className="boton boton-secundario"
        disabled={verificar.isPending}
        onClick={() => verificar.mutate(inscripcion.id)}
      >
        {verificar.isPending ? 'Consultando…' : 'Ya pagué: actualizar estado'}
      </button>
      {sigueSinPago && !verificar.isPending && (
        <p role="status" className="nota">
          {AUN_SIN_PAGO}
        </p>
      )}
      {verificar.isError && !verificar.isPending && (
        <p role="alert" className="error">
          {errorInscripcion(verificar.error).mensaje}
        </p>
      )}
    </div>
  )
}
