import { formatoSoles } from '../../lib/formato'
import { useDatosPagoManual } from './api'
import type { Inscripcion } from './tipos'

// RF-11 · P-06 "Yapear directo o transferir": alternativa a Mercado Pago. La academia
// revisa el voucher y registra el pago en el panel; entonces la inscripción pasa a pagada.
// Los datos salen de la configuración del servidor: si no hay ninguno, no se muestra nada.

export default function PagoManual({ inscripcion }: { inscripcion: Inscripcion }) {
  const { data } = useDatosPagoManual()
  if (!data || !(data.yape || data.cuenta || data.cci)) return null

  return (
    <details className="pago-manual">
      <summary>¿Prefieres yapear o transferir directo?</summary>
      <dl>
        {data.yape && (
          <>
            <dt>Yape</dt>
            <dd>{data.yape}</dd>
          </>
        )}
        {data.cuenta && (
          <>
            <dt>Cuenta {data.banco ?? ''}</dt>
            <dd>{data.cuenta}</dd>
          </>
        )}
        {data.cci && (
          <>
            <dt>CCI</dt>
            <dd>{data.cci}</dd>
          </>
        )}
        {data.titular && (
          <>
            <dt>Titular</dt>
            <dd>{data.titular}</dd>
          </>
        )}
        <dt>Monto exacto</dt>
        <dd>{formatoSoles(inscripcion.monto_total_centimos)}</dd>
        <dt>Mensaje o concepto</dt>
        <dd>{inscripcion.codigo}</dd>
      </dl>
      <p className="nota">
        Escribe el código {inscripcion.codigo} en el mensaje del Yape o en el concepto de la
        transferencia y guarda la captura. La academia confirma tu pago y verás la inscripción como
        pagada. Paga antes de que venza la reserva: si vence y el cupo se ocupa, no se podrá
        matricular.
      </p>
    </details>
  )
}
