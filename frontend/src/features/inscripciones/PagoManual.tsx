import Copiable from '../../components/Copiable'
import { formatoFechaHora, formatoSoles } from '../../lib/formato'
import { useDatosPagoManual, useSitio } from './api'
import EnlaceWhatsapp from './EnlaceWhatsapp'
import type { Inscripcion } from './tipos'

// RF-11 · P-06 "Yapear directo o transferir": alternativa a Mercado Pago. La academia
// revisa el voucher y registra el pago en el panel; entonces la inscripción pasa a pagada.
// El pago cuenta cuando la academia lo registra, no cuando la familia paga.
// Los datos salen de la configuración del servidor: si no hay ninguno, no se muestra nada.

/** Voucher por WhatsApp. El enlace no puede adjuntar la captura: se le recuerda a la familia.
 * El mensaje lleva solo el código y el monto, nunca el nombre ni el DNI del menor. */
function EnviarVoucher({ inscripcion }: { inscripcion: Inscripcion }) {
  const { data } = useSitio()
  if (!data?.whatsapp) return null
  return (
    <>
      <p className="nota">
        Adjunta la captura del pago en el chat de WhatsApp: el enlace no puede hacerlo por ti.
      </p>
      <EnlaceWhatsapp
        etiqueta="Enviar voucher por WhatsApp"
        mensaje={`Hola, envío el voucher de pago de la inscripción ${inscripcion.codigo} por ${formatoSoles(inscripcion.monto_total_centimos)}. Te adjunto la captura a continuación.`}
      />
    </>
  )
}

export default function PagoManual({
  inscripcion,
  abierto = false,
}: {
  inscripcion: Inscripcion
  /** Sin pago en línea es la única opción: se muestra abierto y sin "prefieres". */
  abierto?: boolean
}) {
  const { data } = useDatosPagoManual()
  if (!data || !(data.yape || data.cuenta || data.cci)) return null

  return (
    <details className="pago-manual" open={abierto || undefined}>
      <summary>
        {abierto ? 'Cómo pagar: Yape o transferencia' : '¿Prefieres yapear o transferir directo?'}
      </summary>
      <dl>
        {data.yape && (
          <>
            <dt>Yape</dt>
            <dd>
              <Copiable texto={data.yape} nombre="número de Yape" />
            </dd>
          </>
        )}
        {data.cuenta && (
          <>
            <dt>Cuenta {data.banco ?? ''}</dt>
            <dd>
              <Copiable texto={data.cuenta} nombre="número de cuenta" />
            </dd>
          </>
        )}
        {data.cci && (
          <>
            <dt>CCI</dt>
            <dd>
              <Copiable texto={data.cci} nombre="CCI" />
            </dd>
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
        <dd>
          <Copiable texto={inscripcion.codigo} nombre="código" />
        </dd>
      </dl>
      <p className="nota">
        Escribe el código {inscripcion.codigo} en el mensaje del Yape o en el concepto de la
        transferencia, guarda la captura y envía el voucher a la academia. Tu pago cuenta cuando la
        academia lo registra, no cuando tú pagas: paga lo antes posible. La reserva termina el{' '}
        {formatoFechaHora(inscripcion.reserva_expira_en)}; si el pago no se registra antes, podrías
        perder el cupo.
      </p>
      <EnviarVoucher inscripcion={inscripcion} />
    </details>
  )
}
