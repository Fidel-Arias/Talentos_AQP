import { useDatosPagoManual } from './api'
import EnlaceWhatsapp from './EnlaceWhatsapp'
import { BotonPagar } from './InscripcionPage'
import PagoManual from './PagoManual'
import type { Inscripcion } from './tipos'

// Qué ofrecer para pagar según lo que el servidor tiene configurado (GET /pago-manual):
// - pago_en_linea: botón de Mercado Pago y, si se pide, los datos manuales plegados.
// - sin pago en línea: sin botón, con los datos manuales abiertos; o, si tampoco hay datos
//   manuales, un aviso para que la familia hable con la academia.
// Mientras los datos cargan o si fallan, se mantiene el botón (el backend responde 503 si no
// hay pago en línea). Es el único lugar donde se decide esto.

export default function OpcionesDePago({
  inscripcion,
  enResumen = false,
  conManualPlegado = true,
}: {
  inscripcion: Inscripcion
  /** En el resumen de la inscripción: con texto de apoyo y el botón en su fila de acciones. */
  enResumen?: boolean
  /** Con pago en línea, ofrecer también los datos manuales (plegados). */
  conManualPlegado?: boolean
}) {
  const { data } = useDatosPagoManual()
  const hayManual = Boolean(data && (data.yape || data.cuenta || data.cci))

  if (data && !data.pago_en_linea) {
    return (
      <>
        {enResumen && (
          <p className="nota">
            Si la reserva vence sin que la academia registre el pago, el cupo se libera.
          </p>
        )}
        {hayManual ? (
          <PagoManual inscripcion={inscripcion} abierto />
        ) : (
          <>
            <p className="info" role="status">
              La academia te indicará cómo pagar. Comunícate con ella con tu código{' '}
              {inscripcion.codigo}.
            </p>
            <EnlaceWhatsapp
              mensaje={`Hola, quiero saber cómo pagar la inscripción ${inscripcion.codigo}.`}
            />
          </>
        )}
      </>
    )
  }
  return (
    <>
      {enResumen && (
        <p className="nota">
          Pagas con Yape o tarjeta en Mercado Pago. Si la reserva vence sin pago, el cupo se libera.
        </p>
      )}
      {enResumen ? (
        <div className="acciones">
          <BotonPagar inscripcion={inscripcion} />
        </div>
      ) : (
        <BotonPagar inscripcion={inscripcion} />
      )}
      {conManualPlegado && <PagoManual inscripcion={inscripcion} />}
    </>
  )
}
