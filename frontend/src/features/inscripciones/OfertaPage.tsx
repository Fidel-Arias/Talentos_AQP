import { useState } from 'react'
import { Link } from 'react-router'
import { formatoFecha, formatoSoles, rangoHoras } from '../../lib/formato'
import { useOferta, useSitio } from './api'
import type { Categoria, Franja, Oferta, Sitio, Turno } from './tipos'

// VG-6 · P-01: landing y oferta pública (RF-01, RF-02).

const TURNOS: { turno: Turno; nombre: string }[] = [
  { turno: 'manana', nombre: 'Mañana' },
  { turno: 'tarde', nombre: 'Tarde' },
]

const POCOS_CUPOS = 5

function TextoCupos({ cupos }: { cupos: number }) {
  if (cupos <= 0) return <span className="cupos cupos-agotado">Sin cupos</span>
  if (cupos <= POCOS_CUPOS) {
    return (
      <span className="cupos cupos-pocos">
        {cupos === 1 ? 'Último cupo' : `Últimos ${cupos} cupos`}
      </span>
    )
  }
  return <span className="cupos cupos-libres">{cupos} cupos libres</span>
}

interface PropsTarjeta {
  franja: Franja
  categoria?: Categoria
  abiertas: boolean
}

function TarjetaFranja({ franja, categoria, abiertas }: PropsTarjeta) {
  const sinCupos = franja.cupos_libres <= 0
  return (
    <li className="tarjeta-franja">
      <div>
        <strong>{categoria?.nombre ?? 'Categoría'}</strong>
        <span className="horas">{rangoHoras(franja.hora_inicio, franja.hora_fin)}</span>
      </div>
      <TextoCupos cupos={franja.cupos_libres} />
      {/* Sin cupos ya se dice en el texto de arriba: no se repite con un botón apagado */}
      {!abiertas || sinCupos ? null : (
        <Link
          to={`/matricula?franja=${franja.id}`}
          className="boton boton-secundario"
          aria-label={`Inscribir en ${categoria?.nombre ?? 'esta franja'}, ${rangoHoras(franja.hora_inicio, franja.hora_fin)}`}
        >
          Inscribir
        </Link>
      )}
    </li>
  )
}

function HorariosPorSede({ oferta }: { oferta: Oferta }) {
  const [sedeId, setSedeId] = useState(oferta.sedes[0]?.id)
  const categorias = new Map(oferta.categorias.map((c) => [c.id, c]))
  const franjasSede = oferta.franjas
    .filter((f) => f.sede_id === sedeId)
    .sort((a, b) => a.hora_inicio.localeCompare(b.hora_inicio))

  return (
    <section aria-labelledby="titulo-horarios">
      <h2 id="titulo-horarios">Horarios y cupos</h2>
      <div className="selector-sede" role="group" aria-label="Sede">
        {oferta.sedes.map((sede) => (
          <button
            key={sede.id}
            type="button"
            aria-pressed={sede.id === sedeId}
            onClick={() => setSedeId(sede.id)}
          >
            {sede.nombre}
          </button>
        ))}
      </div>
      {TURNOS.map(({ turno, nombre }) => {
        const franjas = franjasSede.filter((f) => f.turno === turno)
        if (franjas.length === 0) return null
        return (
          <div key={turno}>
            <h3>{nombre}</h3>
            <ul className="lista-franjas">
              {franjas.map((franja) => (
                <TarjetaFranja
                  key={franja.id}
                  franja={franja}
                  categoria={categorias.get(franja.categoria_id)}
                  abiertas={oferta.periodo.inscripciones_abiertas}
                />
              ))}
            </ul>
          </div>
        )
      })}
      {franjasSede.length === 0 && <p>Esta sede aún no tiene horarios publicados.</p>}
    </section>
  )
}

function Niveles({ oferta }: { oferta: Oferta }) {
  return (
    <section aria-labelledby="titulo-niveles">
      <h2 id="titulo-niveles">Niveles y días de entrenamiento</h2>
      <ul className="lista-simple">
        {[...oferta.niveles]
          .sort((a, b) => a.orden - b.orden)
          .map((nivel) => (
            <li key={nivel.id}>
              <strong>{nivel.nombre}</strong> {nivel.dias.nombre}
            </li>
          ))}
      </ul>
      <p className="nota">
        Los alumnos nuevos rinden un examen de rendimiento el primer día de clases (
        {formatoFecha(oferta.periodo.fecha_inicio_clases)}). Según su nivel, entrenan en los días
        indicados.
      </p>
    </section>
  )
}

function Precios({ oferta }: { oferta: Oferta }) {
  const { tarifas } = oferta
  // Solo se publican los planes con precio: un "por confirmar" no va en el sitio final.
  const filas = (
    [
      ['Matrícula (anual)', tarifas.matricula],
      ['Mensualidad', tarifas.mensual],
      ['Plan semestral', tarifas.semestral],
      ['Plan anual', tarifas.anual],
    ] as [string, number | null][]
  ).filter((fila): fila is [string, number] => fila[1] !== null)
  return (
    <section aria-labelledby="titulo-precios">
      <h2 id="titulo-precios">Precios {oferta.periodo.nombre}</h2>
      <table className="tabla-precios">
        <tbody>
          {filas.map(([concepto, monto]) => (
            <tr key={concepto}>
              <th scope="row">{concepto}</th>
              <td>{formatoSoles(monto)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="aviso" role="note">
        <strong>No hay devoluciones:</strong> los pagos de matrícula y mensualidad no son
        reembolsables.
      </p>
    </section>
  )
}

/** Lo que se promete sobre el pago depende de lo que el servidor tiene configurado: mientras
 * carga, si falla o si no hay ninguna forma de pago, no se afirma nada. */
function textoDePago(sitio: Sitio | undefined): string | null {
  if (sitio?.pago_en_linea) return 'Paga con Yape o tarjeta'
  if (sitio?.pago_manual) return 'Paga con Yape o transferencia'
  return null
}

export default function OfertaPage() {
  const { data: oferta, isPending, isError, refetch } = useOferta()
  const { data: sitio } = useSitio()
  const textoPago = textoDePago(sitio)

  return (
    <div className="oferta">
      <section className="portada">
        <div>
          <h1>
            Academia de vóley <span>Talentos AQP</span>
          </h1>
          {oferta && (
            <p className="estado-inscripciones">
              {oferta.periodo.inscripciones_abiertas
                ? `Inscripciones ${oferta.periodo.nombre} abiertas`
                : `Las inscripciones ${oferta.periodo.nombre} aún no están abiertas`}
            </p>
          )}
          <p>
            Entrenamientos de vóley para niños de 5 a 12 años y señoritas de 13 a 17 en Arequipa.
            Elige tu sede y horario, y matricula en línea en pocos minutos.
          </p>
          <ul className="destacados">
            <li>Sedes Don Bosco y Cayma</li>
            <li>
              {oferta
                ? `Matrícula ${formatoSoles(oferta.tarifas.matricula)} anual`
                : 'Matrícula S/ 35 anual'}
            </li>
            <li>
              {oferta
                ? `Mensualidad ${formatoSoles(oferta.tarifas.mensual)}`
                : 'Mensualidad S/ 175'}
            </li>
            {textoPago && <li>{textoPago}</li>}
          </ul>
          {(!oferta || oferta.periodo.inscripciones_abiertas) && (
            <p>
              <Link to="/matricula" className="boton">
                Matricular
              </Link>
            </p>
          )}
        </div>
        {/* Decorativo: el nombre del club ya está en el título. */}
        <div className="contenedor-escudo">
          <img className="escudo-portada" src="/escudo.png" alt="" width="400" height="400" />
        </div>
      </section>

      {isPending && <p role="status">Cargando horarios…</p>}
      {isError && (
        <div role="alert" className="error">
          <p>No pudimos cargar los horarios. Revisa tu internet e inténtalo de nuevo.</p>
          <button type="button" className="boton" onClick={() => void refetch()}>
            Reintentar
          </button>
        </div>
      )}
      {oferta && (
        <>
          <HorariosPorSede oferta={oferta} />
          <Niveles oferta={oferta} />
          <Precios oferta={oferta} />
        </>
      )}
    </div>
  )
}
