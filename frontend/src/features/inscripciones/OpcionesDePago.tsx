import { useDatosPagoManual } from './api'
import EnlaceWhatsapp from './EnlaceWhatsapp'
import { BotonPagar } from './InscripcionPage'
import PagoManual from './PagoManual'
import TarjetaYape from './TarjetaYape'
import type { Inscripcion } from './tipos'

// Qué ofrecer para pagar según lo que el servidor tiene configurado (GET /pago-manual):
// - Hoy se paga solo con Yape: la tarjeta con el QR y el número, siempre a la vista.
//   Sin Yape pero con cuenta o CCI se mantiene el pago manual de antes; sin nada, un aviso
//   para que la familia hable con la academia.
// - pago_en_linea (Mercado Pago, en pausa): botón de pagar y, debajo, el pago manual.
// Mientras los datos cargan, o si fallan, no se ofrece ningún botón: no se sabe qué se acepta.
// Es el único lugar donde se decide esto.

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
  const { data, isPending, isError, refetch } = useDatosPagoManual()

  if (isPending) return <p role="status">Cargando cómo pagar…</p>
  if (isError) {
    return (
      <div role="alert" className="alerta-error">
        <p>No pudimos cargar cómo pagar. Revisa tu internet e inténtalo de nuevo.</p>
        <button type="button" className="boton" onClick={() => void refetch()}>
          Reintentar
        </button>
        <EnlaceWhatsapp
          mensaje={`Hola, quiero saber cómo pagar la inscripción ${inscripcion.codigo}.`}
        />
      </div>
    )
  }

  const hayYape = Boolean(data.yape)
  const hayManual = hayYape || Boolean(data.cuenta || data.cci)
  // Yape va siempre abierto; la cuenta de respaldo, abierta si es la única opción.
  const manual = hayYape ? (
    <TarjetaYape inscripcion={inscripcion} />
  ) : (
    <PagoManual inscripcion={inscripcion} abierto={!data.pago_en_linea} />
  )

  if (!data.pago_en_linea) {
    return (
      <>
        {enResumen && (
          <p className="nota">
            Si la reserva vence sin que la academia registre el pago, el cupo se libera.
          </p>
        )}
        {hayManual ? (
          manual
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
      {conManualPlegado && manual}
    </>
  )
}
