import { useState, type FormEvent } from 'react'
import { diasCortos, rangoHoras } from '../../lib/formato'
import { useOferta } from '../inscripciones/api'
import {
  useCambiarCanchas,
  useCambiarFranja,
  useCanchas,
  useCrearFranja,
  useFranjasAdmin,
} from './api'
import { mensajeError } from './errores'
import type { Cancha, FranjaAdmin, HorarioAdmin } from './tipos'

// P-15, pestaña Franjas: horarios editables desde el panel.
// - Horas de cada franja (los inscritos pasan al nuevo horario).
// - Canchas de cada grupo de días: definen el cupo (15 por cancha).
// - Activar o desactivar una franja en la oferta, y crear franjas nuevas.

const cuposDe = (ids: number[], canchas: Cancha[]) =>
  canchas.filter((c) => ids.includes(c.id)).reduce((total, c) => total + c.capacidad, 0)

function Resultado({ exito, error }: { exito: string | null; error: unknown }) {
  if (error) {
    return (
      <p role="alert" className="error">
        {mensajeError(error)}
      </p>
    )
  }
  return exito ? <p role="status">{exito}</p> : null
}

function CasillasCanchas({
  canchas,
  elegidas,
  onCambiar,
}: {
  canchas: Cancha[]
  elegidas: number[]
  onCambiar: (ids: number[]) => void
}) {
  return (
    <div className="casillas-canchas">
      {canchas.map((c) => (
        <label key={c.id} className="casilla">
          <input
            type="checkbox"
            checked={elegidas.includes(c.id)}
            onChange={(e) =>
              onCambiar(
                e.target.checked ? [...elegidas, c.id] : elegidas.filter((id) => id !== c.id),
              )
            }
          />
          {c.nombre}
        </label>
      ))}
    </div>
  )
}

function CanchasHorario({ horario, canchas }: { horario: HorarioAdmin; canchas: Cancha[] }) {
  const cambiar = useCambiarCanchas()
  const [elegidas, setElegidas] = useState(horario.canchas)
  const cupos = cuposDe(elegidas, canchas)
  const sinCambios =
    elegidas.length === horario.canchas.length &&
    elegidas.every((id) => horario.canchas.includes(id))

  function enviar(e: FormEvent) {
    e.preventDefault()
    cambiar.mutate({ horarioId: horario.id, canchas: elegidas })
  }

  return (
    <form
      className="formulario-admin"
      onSubmit={enviar}
      aria-label={`Canchas ${horario.dias.nombre}`}
    >
      <h4>{horario.dias.nombre}</h4>
      <CasillasCanchas canchas={canchas} elegidas={elegidas} onCambiar={setElegidas} />
      <p className="nota">
        {cupos} cupos · {horario.ocupados} inscritos
      </p>
      <button
        type="submit"
        className="boton boton-secundario"
        disabled={cambiar.isPending || elegidas.length === 0 || sinCambios}
      >
        Guardar cupos
      </button>
      <Resultado exito={cambiar.isSuccess ? 'Cupos guardados.' : null} error={cambiar.error} />
    </form>
  )
}

function EditarFranja({ franja, canchas }: { franja: FranjaAdmin; canchas: Cancha[] }) {
  const cambiar = useCambiarFranja()
  const [inicio, setInicio] = useState(franja.hora_inicio)
  const [fin, setFin] = useState(franja.hora_fin)
  const [aviso, setAviso] = useState<string | null>(null)
  const canchasSede = canchas.filter((c) => c.sede_id === franja.sede_id && c.activa)

  function enviar(e: FormEvent) {
    e.preventDefault()
    if (!inicio || !fin || fin <= inicio) {
      setAviso('La hora de fin debe ser posterior a la de inicio.')
      return
    }
    setAviso(null)
    cambiar.mutate({ id: franja.id, hora_inicio: inicio, hora_fin: fin })
  }

  return (
    <div className="editar-franja">
      <form className="formulario-admin" onSubmit={enviar} aria-label="Horas de la franja">
        <h4>Horas</h4>
        <label>
          Inicio
          <input type="time" value={inicio} onChange={(e) => setInicio(e.target.value)} />
        </label>
        <label>
          Fin
          <input type="time" value={fin} onChange={(e) => setFin(e.target.value)} />
        </label>
        <p className="nota">Los alumnos ya inscritos en esta franja pasan al nuevo horario.</p>
        <button type="submit" className="boton" disabled={cambiar.isPending}>
          Guardar horas
        </button>
        {aviso && (
          <p role="alert" className="error">
            {aviso}
          </p>
        )}
        <Resultado exito={cambiar.isSuccess ? 'Horas guardadas.' : null} error={cambiar.error} />
      </form>
      {franja.horarios.map((h) => (
        <CanchasHorario key={h.id} horario={h} canchas={canchasSede} />
      ))}
    </div>
  )
}

function NuevaFranjaForm({ canchas }: { canchas: Cancha[] }) {
  const { data: oferta } = useOferta()
  const crear = useCrearFranja()
  const [sedeId, setSedeId] = useState<number | null>(null)
  const [categoriaId, setCategoriaId] = useState<number | null>(null)
  const [inicio, setInicio] = useState('')
  const [fin, setFin] = useState('')
  const [elegidas, setElegidas] = useState<number[]>([])
  const [aviso, setAviso] = useState<string | null>(null)
  if (!oferta) return null

  const sede = sedeId ?? oferta.sedes[0]?.id
  const canchasSede = canchas.filter((c) => c.sede_id === sede && c.activa)
  const categoria = categoriaId ?? oferta.categorias[0]?.id

  function enviar(e: FormEvent) {
    e.preventDefault()
    if (!sede || !categoria) return setAviso('Elige la sede y la categoría.')
    if (!inicio || !fin || fin <= inicio) {
      return setAviso('La hora de fin debe ser posterior a la de inicio.')
    }
    if (elegidas.length === 0) return setAviso('Elige al menos una cancha.')
    setAviso(null)
    crear.mutate({
      sede_id: sede,
      categoria_id: categoria,
      hora_inicio: inicio,
      hora_fin: fin,
      canchas: elegidas,
    })
  }

  return (
    <form className="formulario-admin" onSubmit={enviar} aria-label="Nueva franja">
      <h3>Nueva franja</h3>
      <label>
        Sede
        <select
          value={sede}
          onChange={(e) => {
            setSedeId(Number(e.target.value))
            setElegidas([])
          }}
        >
          {oferta.sedes.map((s) => (
            <option key={s.id} value={s.id}>
              {s.nombre}
            </option>
          ))}
        </select>
      </label>
      <label>
        Categoría
        <select value={categoria} onChange={(e) => setCategoriaId(Number(e.target.value))}>
          {oferta.categorias.map((c) => (
            <option key={c.id} value={c.id}>
              {c.nombre}
            </option>
          ))}
        </select>
      </label>
      <label>
        Inicio
        <input type="time" value={inicio} onChange={(e) => setInicio(e.target.value)} />
      </label>
      <label>
        Fin
        <input type="time" value={fin} onChange={(e) => setFin(e.target.value)} />
      </label>
      <fieldset>
        <legend>Canchas</legend>
        <CasillasCanchas canchas={canchasSede} elegidas={elegidas} onCambiar={setElegidas} />
      </fieldset>
      <p className="nota">
        Se crea con los dos grupos de días (L-M-V y M-J-S), cada uno con{' '}
        {cuposDe(elegidas, canchasSede)} cupos.
      </p>
      <button type="submit" className="boton" disabled={crear.isPending}>
        Crear franja
      </button>
      {aviso && (
        <p role="alert" className="error">
          {aviso}
        </p>
      )}
      <Resultado exito={crear.isSuccess ? 'Franja creada.' : null} error={crear.error} />
    </form>
  )
}

export default function FranjasAdmin() {
  const { data: franjas, isPending, isError, error } = useFranjasAdmin()
  const { data: canchas = [] } = useCanchas()
  const cambiar = useCambiarFranja()
  const [editando, setEditando] = useState<number | null>(null)
  const [agregando, setAgregando] = useState(false)

  return (
    <>
      <div className="acciones-franjas">
        <button
          type="button"
          className="boton"
          aria-expanded={agregando}
          onClick={() => setAgregando((abierto) => !abierto)}
        >
          {agregando ? 'Cerrar nueva franja' : 'Agregar franja'}
        </button>
      </div>
      {isPending && <p role="status">Cargando…</p>}
      {(isError || cambiar.error) && (
        <p role="alert" className="error">
          {mensajeError(error ?? cambiar.error)}
        </p>
      )}
      {agregando && (
        <div className="nueva-franja">
          <NuevaFranjaForm canchas={canchas} />
        </div>
      )}
      {franjas && (
        <table className="tabla-admin">
          <thead>
            <tr>
              <th>Sede</th>
              <th>Franja</th>
              <th>Categoría</th>
              <th>Cupos por días</th>
              <th>En la oferta</th>
              <th>
                <span className="solo-lector">Acciones</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {franjas.map((f) => (
              <FilaFranja
                key={f.id}
                franja={f}
                canchas={canchas}
                abierta={editando === f.id}
                onEditar={() => setEditando(editando === f.id ? null : f.id)}
                onActivar={(activa) => cambiar.mutate({ id: f.id, activa })}
                ocupado={cambiar.isPending}
              />
            ))}
          </tbody>
        </table>
      )}
    </>
  )
}

function FilaFranja({
  franja: f,
  canchas,
  abierta,
  onEditar,
  onActivar,
  ocupado,
}: {
  franja: FranjaAdmin
  canchas: Cancha[]
  abierta: boolean
  onEditar: () => void
  onActivar: (activa: boolean) => void
  ocupado: boolean
}) {
  return (
    <>
      <tr className={abierta ? 'fila-abierta' : undefined}>
        <td>{f.sede}</td>
        <td>{rangoHoras(f.hora_inicio, f.hora_fin)}</td>
        <td>{f.categoria}</td>
        <td>
          {f.horarios.length === 0
            ? '—'
            : f.horarios.map((h) => (
                <span key={h.id} className="cupos-horario">
                  {diasCortos(h.dias.nombre)}: {h.cupos} cupos · {h.ocupados} inscritos
                </span>
              ))}
        </td>
        <td>
          <label className="casilla">
            <input
              type="checkbox"
              checked={f.activa}
              disabled={ocupado}
              onChange={(e) => onActivar(e.target.checked)}
            />
            {f.activa ? 'Activa' : 'Inactiva'}
          </label>
        </td>
        <td>
          <button
            type="button"
            className="enlace"
            aria-expanded={abierta}
            aria-label={`Editar ${f.sede} ${rangoHoras(f.hora_inicio, f.hora_fin)}`}
            onClick={onEditar}
          >
            {abierta ? 'Cerrar' : 'Editar'}
          </button>
        </td>
      </tr>
      {abierta && (
        <tr>
          <td colSpan={6}>
            {/* key: al guardar, el formulario arranca con los datos nuevos */}
            <EditarFranja
              key={`${f.hora_inicio}-${f.hora_fin}-${f.horarios.map((h) => h.canchas.join('.')).join('|')}`}
              franja={f}
              canchas={canchas}
            />
          </td>
        </tr>
      )}
    </>
  )
}
