import { useState } from 'react'
import { Link } from 'react-router'
import { diasCortos, formatoFecha, formatoSoles, rangoHoras } from '../../lib/formato'
import { useOferta, useSitio } from './api'
import { publicoCategoria } from './categoria'
import type { Categoria, Franja, Oferta, Sitio, Turno } from './tipos'

// VG-6 · P-01: landing y oferta pública (RF-01, RF-02).

const TURNOS: { turno: Turno; nombre: string }[] = [
  { turno: 'manana', nombre: 'Mañana' },
  { turno: 'tarde', nombre: 'Tarde' },
  { turno: 'noche', nombre: 'Noche' },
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
  /** "Varones (todas las edades) y damas desde 18 años" en la mixta de la noche. */
  publico?: string | null
  abiertas: boolean
}

function TarjetaFranja({ franja, categoria, publico, abiertas }: PropsTarjeta) {
  // Cupos por grupo de días: el nivel que se elige al matricular decide cuál le toca.
  const sinCupos = franja.cupos_libres <= 0 || franja.horarios.every((h) => h.cupos_libres <= 0)
  return (
    <li className="tarjeta-franja">
      <div>
        <strong>{categoria?.nombre ?? 'Categoría'}</strong>
        <span className="horas">{rangoHoras(franja.hora_inicio, franja.hora_fin)}</span>
        {publico && <span className="publico">{publico}</span>}
      </div>
      <span className="cupos-dias">
        {franja.horarios.length === 0 ? (
          <TextoCupos cupos={franja.cupos_libres} />
        ) : (
          franja.horarios.map((h) => (
            <span key={h.id}>
              <span className="dias-corto" title={h.dias.nombre}>
                {diasCortos(h.dias.nombre)}:
              </span>{' '}
              <TextoCupos cupos={h.cupos_libres} />
            </span>
          ))
        )}
      </span>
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
  const sedeActual = oferta.sedes.find((s) => s.id === sedeId)
  const categorias = new Map(oferta.categorias.map((c) => [c.id, c]))
  const publicoDe = (id: number) => {
    const categoria = categorias.get(id)
    return categoria ? publicoCategoria(categoria, oferta.categorias) : null
  }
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
      {/* key: al cambiar de sede, sus horarios entran con una transición. */}
      <div key={sedeId} className="panel-cambio">
        {sedeActual?.direccion && <p className="direccion-sede">{sedeActual.direccion}</p>}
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
                    publico={publicoDe(franja.categoria_id)}
                    abiertas={oferta.periodo.inscripciones_abiertas}
                  />
                ))}
              </ul>
            </div>
          )
        })}
        {franjasSede.length === 0 && <p>Esta sede aún no tiene horarios publicados.</p>}
      </div>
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
      <aside className="nota-importante" aria-labelledby="titulo-nota-nivel">
        <p id="titulo-nota-nivel" className="nota-importante-titulo">
          <span aria-hidden="true">⚠️</span> Importante
        </p>
        <p>
          Al matricular <strong>eliges el nivel</strong>, y con él los días de entrenamiento.
        </p>
        <p>
          El{' '}
          <strong>primer día de clases ({formatoFecha(oferta.periodo.fecha_inicio_clases)})</strong>{' '}
          hay un <strong>examen de rendimiento</strong>: si corresponde otro nivel, la academia lo
          cambia.
        </p>
      </aside>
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
  if (sitio?.pago_manual) return 'Paga con Yape'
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
            Entrenamientos de vóley en Arequipa para niños de 6 a 12 años y señoritas de 12 a 17.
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
