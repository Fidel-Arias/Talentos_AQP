import { useEffect, useState, type FormEvent } from 'react'
import Copiable from '../../components/Copiable'
import { formatoFechaHora, formatoSoles } from '../../lib/formato'
import { comprimirImagen } from '../../lib/imagen'
import { useDatosPagoManual, useSitio, useSubirCaptura } from './api'
import EnlaceWhatsapp from './EnlaceWhatsapp'
import { errorInscripcion } from './errores'
import type { CapturaPago, Inscripcion } from './tipos'

// RF-10 y RF-11 · P-06 "Yapear directo o transferir". La familia paga y sube la captura aquí
// mismo (cambio C-17: antes la enviaba por WhatsApp). La academia la ve en el panel y registra
// el pago; entonces la inscripción pasa a pagada. El pago cuenta cuando la academia lo
// registra, no cuando la familia paga.
// Los datos salen de la configuración del servidor: si no hay ninguno, no se muestra nada.

const MAXIMO_CAPTURAS = 3
const TIPOS = 'image/jpeg,image/png,image/webp'

/** URL local para ver la foto antes de enviarla. Sin soporte (o en pruebas), sin vista previa. */
function vistaPrevia(archivo: File): string | null {
  try {
    return URL.createObjectURL(archivo)
  } catch {
    return null
  }
}

/** Elegir la captura (cámara o galería), verla y enviarla. */
function SubirCaptura({ inscripcion }: { inscripcion: Inscripcion }) {
  const subir = useSubirCaptura()
  const [archivo, setArchivo] = useState<File | null>(null)
  const [vista, setVista] = useState<string | null>(null)
  // Lo que confirmó el servidor en esta visita; si no, lo que ya traía la inscripción.
  const [confirmadas, setConfirmadas] = useState<CapturaPago[] | null>(null)

  useEffect(
    () => () => {
      if (vista) URL.revokeObjectURL(vista)
    },
    [vista],
  )

  const capturas = confirmadas ?? inscripcion.capturas ?? []
  const ultima = capturas.at(-1)
  const puedeSubir = capturas.length < MAXIMO_CAPTURAS

  function elegir(elegido: File | null) {
    subir.reset()
    setArchivo(elegido)
    setVista(elegido ? vistaPrevia(elegido) : null)
  }

  async function enviar(evento: FormEvent) {
    evento.preventDefault()
    if (!archivo) return
    const reducida = await comprimirImagen(archivo)
    subir.mutate(
      { id: inscripcion.id, archivo: reducida },
      {
        onSuccess: (actualizada) => {
          setConfirmadas(actualizada.capturas)
          elegir(null)
        },
      },
    )
  }

  return (
    <section className="subir-captura" aria-label="Captura del pago">
      <h4>¿Ya pagaste? Sube la captura</h4>
      {ultima && (
        <p className="nota exito" role="status">
          ✔ Captura enviada el {formatoFechaHora(ultima.subida_en)}. La academia confirmará tu pago
          y verás tu matrícula en Mis inscripciones.
        </p>
      )}
      {puedeSubir && (
        <form onSubmit={(e) => void enviar(e)}>
          <label className="boton boton-secundario boton-archivo">
            {ultima ? 'Subir otra captura' : 'Elegir captura'}
            <input
              type="file"
              accept={TIPOS}
              className="entrada-archivo"
              onChange={(e) => elegir(e.target.files?.[0] ?? null)}
            />
          </label>
          {archivo && (
            <>
              {vista && (
                <img src={vista} alt="Vista previa de la captura" className="captura-vista" />
              )}
              <button type="submit" className="boton" disabled={subir.isPending}>
                {subir.isPending ? 'Enviando…' : 'Enviar captura'}
              </button>
            </>
          )}
        </form>
      )}
      {subir.isError && (
        <p role="alert" className="error">
          {errorInscripcion(subir.error).mensaje}
        </p>
      )}
    </section>
  )
}

/** Para dudas con el pago. El mensaje lleva solo el código, nunca el nombre ni el DNI. */
function Dudas({ inscripcion }: { inscripcion: Inscripcion }) {
  const { data } = useSitio()
  if (!data?.whatsapp) return null
  return (
    <EnlaceWhatsapp
      etiqueta="¿Dudas con tu pago? Escríbenos por WhatsApp"
      mensaje={`Hola, tengo una consulta sobre el pago de la inscripción ${inscripcion.codigo}.`}
    />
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
        transferencia y sube aquí la captura del pago. Tu pago cuenta cuando la academia lo
        registra, no cuando tú pagas: paga lo antes posible. La reserva termina el{' '}
        {formatoFechaHora(inscripcion.reserva_expira_en)}; si el pago no se registra antes, podrías
        perder el cupo.
      </p>
      <SubirCaptura inscripcion={inscripcion} />
      <Dudas inscripcion={inscripcion} />
    </details>
  )
}
