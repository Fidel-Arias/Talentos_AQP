import qrGrupo from '../../assets/whatsapp-grupo-qr.png'

// Grupo de WhatsApp de la academia: avisos, horarios y novedades. Se muestra en Mis inscripciones
// solo cuando la academia ya confirmó el pago (ver pagoConfirmado en estados.ts).
// El QR es el que generó la academia en WhatsApp. En celular no se puede escanear la propia
// pantalla, por eso también va el enlace de invitación (el mismo que trae el QR).
// Si la academia cambia el enlace del grupo, cambiar las dos cosas a la vez.

export const ENLACE_GRUPO_WHATSAPP = 'https://chat.whatsapp.com/JicTpBk614dB5nW4noenGT'

export default function GrupoWhatsapp({ urlQr = qrGrupo }: { urlQr?: string }) {
  return (
    <div className="gw-contenedor">
      <section className="grupo-whatsapp" aria-labelledby="grupo-whatsapp-titulo">
        <div className="gw-qr">
          <img
            src={urlQr}
            alt="Código QR para unirse al grupo de WhatsApp Talentos Arequipa Vóley"
            width="160"
            height="160"
            loading="lazy"
          />
        </div>
        <div className="gw-texto">
          <h2 id="grupo-whatsapp-titulo">Únete al grupo de WhatsApp</h2>
          <p>
            En el grupo <strong>Talentos Arequipa Vóley</strong> compartimos avisos, horarios y
            novedades de la temporada. Escanea el código con la cámara de WhatsApp o toca el botón.
          </p>
          <a
            className="boton gw-boton"
            href={ENLACE_GRUPO_WHATSAPP}
            target="_blank"
            rel="noopener noreferrer"
          >
            Unirme al grupo
          </a>
        </div>
      </section>
    </div>
  )
}
