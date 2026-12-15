import { useEffect, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router'
import { formatoFecha, rangoHoras } from '../../lib/formato'
import { useMisInscripciones, useVerificarPago } from './api'
import BotonComprobante from './BotonComprobante'
import EnlaceWhatsapp from './EnlaceWhatsapp'
import OpcionesDePago from './OpcionesDePago'
import { reservaVigente } from './estados'
import type { Inscripcion } from './tipos'

// Páginas de retorno de Mercado Pago Checkout Pro (back_urls): exito | pendiente | error (VG-9).
// El resultado de la URL nunca prueba el pago: lo que se muestra sale del estado de la
// inscripción en el backend, que se confirma por webhook y puede tardar unos segundos.

const CADA_MS = 3_000
const MAXIMO_MS = 60_000
// El respaldo del webhook consulta a Mercado Pago, con un límite de 10 por minuto en el backend.
const VERIFICAR_CADA_MS = 12_000

function Confirmada({ inscripcion: i }: { inscripcion: Inscripcion }) {
  const examen = i.estado === 'pendiente_examen'
  return (
    <div role="status">
      <h2>Pago confirmado</h2>
      <p>
        Alumno: {i.alumno.nombres} {i.alumno.apellidos}
      </p>
      <p>
        {i.sede} · {rangoHoras(i.hora_inicio, i.hora_fin)}
      </p>
      {i.estado === 'en_revision' ? (
        <p>La academia te asignará un horario y te avisará.</p>
      ) : (
        <p>
          {examen ? 'Examen de rendimiento' : 'Primer día'}: {formatoFecha(i.fecha_inicio)},{' '}
          {i.hora_inicio}
        </p>
      )}
      <BotonComprobante inscripcion={i} />
    </div>
  )
}

function SinConfirmar({
  inscripcion: i,
  resultado,
  agotado,
}: {
  inscripcion: Inscripcion
  resultado: string
  agotado: boolean
}) {
  const vigente = reservaVigente(i)

  if (resultado === 'exito' || resultado === 'pendiente') {
    // Con pago en curso nunca se invita a pagar de nuevo (riesgo de cobro doble). Aunque la
    // reserva figure vencida, el webhook aún puede confirmar un pago tardío: se espera.
    if (!agotado) {
      return (
        <p role="status">
          {resultado === 'pendiente'
            ? 'Tu pago está pendiente en Mercado Pago. Estamos confirmando tu pago…'
            : 'Estamos confirmando tu pago…'}
        </p>
      )
    }
    if (!vigente) {
      return (
        <>
          <p role="status">
            Tu reserva venció y todavía no vemos el pago. Si te cobraron, comunícate con la academia
            y te ayudaremos. No pagues otra vez.
          </p>
          <EnlaceWhatsapp
            mensaje={`Hola, mi reserva de la inscripción ${i.codigo} venció y todavía no veo mi pago confirmado. Si me cobraron, ¿pueden ayudarme?`}
          />
        </>
      )
    }
    return (
      <p role="status">
        La confirmación está tardando más de lo normal. Revisa en Mis inscripciones en unos minutos.
        No vuelvas a pagar.
      </p>
    )
  }

  if (vigente) {
    return (
      <>
        <p role="status">El pago no se completó. Puedes intentarlo de nuevo.</p>
        <OpcionesDePago inscripcion={i} conManualPlegado={false} />
      </>
    )
  }
  return (
    <>
      <p role="status">El pago no se completó y tu reserva venció.</p>
      <p>
        <Link to="/matricula" className="boton">
          Volver a inscribir
        </Link>
      </p>
    </>
  )
}

// external_reference es el id de la inscripción (también se admite su código).
const buscar = (datos: Inscripcion[] | undefined, referencia: string | null) =>
  referencia
    ? datos?.find((i) => i.codigo === referencia || String(i.id) === referencia)
    : undefined

export default function ResultadoPagoPage() {
  const { resultado = 'error' } = useParams()
  const [params] = useSearchParams()
  const referencia = params.get('external_reference')
  const [agotado, setAgotado] = useState(false)
  // Mientras la inscripción siga pendiente_pago (y no sea un error), se consulta cada 3 s.
  const {
    data: inscripciones,
    isPending,
    isError,
    refetch,
  } = useMisInscripciones((datos) => {
    if (agotado || resultado === 'error') return false
    const estado = buscar(datos, referencia)?.estado
    return estado === 'pendiente_pago' || estado === 'vencida' ? CADA_MS : false
  })
  const inscripcion = buscar(inscripciones, referencia)
  const { mutate: verificar } = useVerificarPago()

  useEffect(() => {
    const id = setTimeout(() => setAgotado(true), MAXIMO_MS)
    return () => clearTimeout(id)
  }, [])

  // Respaldo del webhook: al llegar y luego cada 12 s se pregunta a Mercado Pago por el pago.
  // Un error de la verificación no se muestra: la consulta de la lista sigue su curso.
  const verificarId =
    (resultado === 'exito' || resultado === 'pendiente') &&
    (inscripcion?.estado === 'pendiente_pago' || inscripcion?.estado === 'vencida') &&
    !agotado
      ? inscripcion.id
      : null
  useEffect(() => {
    if (verificarId === null) return
    verificar(verificarId)
    const id = setInterval(() => verificar(verificarId), VERIFICAR_CADA_MS)
    return () => clearInterval(id)
  }, [verificarId, verificar])

  const confirmada =
    inscripcion && ['pendiente_examen', 'matriculada', 'en_revision'].includes(inscripcion.estado)

  return (
    <section>
      <h1>Resultado del pago</h1>
      {isPending && <p role="status">Cargando…</p>}
      {isError && (
        <div role="alert" className="alerta-error">
          <p>No pudimos cargar tu inscripción. Revisa tu internet e inténtalo de nuevo.</p>
          <button type="button" className="boton" onClick={() => void refetch()}>
            Reintentar
          </button>
        </div>
      )}
      {inscripciones && !inscripcion && (
        <p>
          No pudimos identificar tu inscripción. Revisa su estado en Mis inscripciones antes de
          volver a pagar.
        </p>
      )}
      {inscripcion && <p>Código de inscripción: {inscripcion.codigo}</p>}
      {inscripcion && confirmada && <Confirmada inscripcion={inscripcion} />}
      {(inscripcion?.estado === 'pendiente_pago' || inscripcion?.estado === 'vencida') && (
        <SinConfirmar inscripcion={inscripcion} resultado={resultado} agotado={agotado} />
      )}
      {inscripcion?.estado === 'anulada' && (
        <>
          <p role="status">
            Esta inscripción fue anulada. Si te cobraron, comunícate con la academia.
          </p>
          <EnlaceWhatsapp
            mensaje={`Hola, mi inscripción ${inscripcion.codigo} figura anulada. Si me cobraron, ¿pueden ayudarme?`}
          />
        </>
      )}
      <p>
        <Link to="/mis-inscripciones">Ver mis inscripciones</Link>
      </p>
    </section>
  )
}
