import { useState } from 'react'
import Copiable from '../../components/Copiable'
import { formatoSoles } from '../../lib/formato'
import { useDatosPagoManual } from './api'
import GrupoWhatsapp from './GrupoWhatsapp'
import SubirCaptura from './SubirCaptura'
import type { Inscripcion } from './tipos'
import { agruparNumero, URL_LOGO_YAPE, URL_QR_YAPE } from './yape'

// Pago con Yape: la familia escanea el QR o yapea al número y sube la captura aquí (cambio C-17).
// La academia registra el pago en el panel; el pago cuenta desde ese momento (RF-11).
// Las imágenes (QR y logo) salen de src/assets/yape/; si faltan se muestran marcadores.

/** Logotipo de reemplazo mientras no exista assets/yape/logo.*: letras redondeadas con un globo de
 * diálogo turquesa. Es una figura propia, no una copia del logo oficial de Yape. */
function LogoDeReemplazo() {
  return (
    <svg
      className="ty-logo"
      role="img"
      aria-label="Yape"
      viewBox="0 0 150 56"
      xmlns="http://www.w3.org/2000/svg"
    >
      <text
        x="0"
        y="42"
        fill="#fff"
        fontFamily="'Arial Rounded MT Bold', ui-rounded, 'Nunito', system-ui, sans-serif"
        fontSize="44"
        fontWeight="900"
        stroke="#fff"
        strokeWidth="1.5"
        strokeLinejoin="round"
      >
        yape
      </text>
      <path
        d="M118 4h26a6 6 0 0 1 6 6v14a6 6 0 0 1-6 6h-14l-8 7v-7h-4a6 6 0 0 1-6-6V10a6 6 0 0 1 6-6z"
        fill="#10cbb5"
      />
      <text
        x="131"
        y="24"
        textAnchor="middle"
        fill="#1d2430"
        fontFamily="system-ui, sans-serif"
        fontSize="15"
        fontWeight="800"
      >
        S/
      </text>
    </svg>
  )
}

function extension(url: string): string {
  return /\.(png|jpe?g|webp|svg)(?=[?#]|$)/i.exec(url)?.[0] ?? ''
}

export default function TarjetaYape({
  inscripcion,
  urlQr = URL_QR_YAPE,
  urlLogo = URL_LOGO_YAPE,
}: {
  inscripcion: Inscripcion
  /** Imagen del QR; null si no existe. Por defecto, la de assets/yape/. */
  urlQr?: string | null
  /** Logo de Yape; null para usar el de reemplazo. */
  urlLogo?: string | null
}) {
  const { data } = useDatosPagoManual()
  const [recienSubida, setRecienSubida] = useState(false)
  if (!data?.yape) return null
  const titular = data.titular
  // El grupo de WhatsApp se ofrece solo a quien ya envió su captura, ahora o en otra visita.
  const hayCaptura = recienSubida || (inscripcion.capturas ?? []).length > 0

  return (
    <section className="tarjeta-yape" aria-label="Pagar con Yape">
      <div className="ty-registrada" role="status">
        <p className="ty-registrada-titulo">Tu inscripción fue registrada</p>
        <p>
          La academia revisará tu pago. Tu cupo quedará confirmado únicamente cuando verifiquemos
          que el pago se realizó correctamente.
        </p>
      </div>
      <div className="ty-cuerpo">
        <div className="ty-yape">
          {urlLogo ? <img className="ty-logo" src={urlLogo} alt="Yape" /> : <LogoDeReemplazo />}
          <div className="ty-qr">
            {urlQr ? (
              <img
                src={urlQr}
                alt={`Código QR para yapear a ${titular ?? 'la academia'}`}
                width="240"
                height="240"
              />
            ) : (
              <div className="ty-qr-vacio">
                <p>
                  <strong>Aquí irá el código QR</strong>
                </p>
                <p>Mientras tanto, yapea al número</p>
              </div>
            )}
          </div>
          {urlQr && (
            <p className="ty-ayuda">
              <a className="ty-guardar" href={urlQr} download={`qr-yape${extension(urlQr)}`}>
                Guardar QR
              </a>
              <span>En Yape puedes subir el QR desde tu galería, o copiar el número.</span>
            </p>
          )}
          {titular && <p className="ty-titular">{titular}</p>}
          <Copiable
            className="ty-numero"
            texto={data.yape.replace(/\D/g, '')}
            visible={agruparNumero(data.yape)}
            nombre="número de Yape"
          />
        </div>

        <div className="ty-pago">
          <p className="ty-etiqueta">Monto exacto</p>
          <p className="ty-monto">{formatoSoles(inscripcion.monto_total_centimos)}</p>
          <p className="ty-etiqueta">Código de inscripción</p>
          <Copiable className="ty-codigo" texto={inscripcion.codigo} nombre="código" />

          <h3 className="ty-titulo">Cómo pagar</h3>
          <ol className="ty-pasos">
            <li>
              {urlQr
                ? 'Escanea el QR con Yape o yapea al número.'
                : 'Yapea al número de la academia.'}
            </li>
            <li>Escribe el código en el mensaje y paga el monto exacto.</li>
            <li>Sube aquí la captura del pago.</li>
          </ol>
          <SubirCaptura inscripcion={inscripcion} onSubida={() => setRecienSubida(true)} />

          <p className="aviso ty-aviso">
            La academia revisará tu pago en un plazo máximo de 48 horas. Si el pago no se verifica
            correctamente, la separación de tu cupo puede ser modificada.
          </p>
        </div>
      </div>
      {hayCaptura && <GrupoWhatsapp />}
    </section>
  )
}
