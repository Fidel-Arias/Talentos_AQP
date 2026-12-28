import { useState, type FormEvent } from 'react'
import type { Categoria } from '../inscripciones/tipos'
import { useCategoriasAdmin, useGuardarCategoria } from './api'
import { mensajeError } from './errores'
import type { CategoriaEntrada } from './tipos'

// Pestaña Edades: nombre, edades y sexo de cada categoría. La edad se cuenta en la fecha de
// corte del periodo. Solo afecta a las inscripciones nuevas. Una mixta puede pedir a las
// mujeres otra edad mínima (noche: varones de toda edad y damas desde 18).

const SEXOS = [
  { valor: '', texto: 'Mixta' },
  { valor: 'F', texto: 'Solo mujeres' },
  { valor: 'M', texto: 'Solo varones' },
] as const

function FormCategoria({
  categoria,
  onCreada,
}: {
  categoria: Categoria | null
  onCreada?: () => void
}) {
  const guardar = useGuardarCategoria()
  const [nombre, setNombre] = useState(categoria?.nombre ?? '')
  const [edadMin, setEdadMin] = useState(String(categoria?.edad_min ?? ''))
  const [edadMax, setEdadMax] = useState(String(categoria?.edad_max ?? ''))
  const [sexo, setSexo] = useState<string>(categoria?.sexo ?? '')
  const [edadMujeres, setEdadMujeres] = useState(String(categoria?.edad_min_femenino ?? ''))
  const [aviso, setAviso] = useState<string | null>(null)
  const nueva = categoria === null

  function enviar(e: FormEvent) {
    e.preventDefault()
    const min = Number(edadMin)
    const max = Number(edadMax)
    if (nombre.trim().length < 2) return setAviso('Escribe el nombre.')
    if (!Number.isInteger(min) || !Number.isInteger(max) || min < 3 || max > 99) {
      return setAviso('Las edades van de 3 a 99 años.')
    }
    if (max < min) return setAviso('La edad máxima no puede ser menor que la mínima.')
    // Solo en mixtas; vacío = la misma edad mínima para todos.
    const minMujeres = sexo === '' && edadMujeres.trim() !== '' ? Number(edadMujeres) : null
    if (minMujeres !== null) {
      if (!Number.isInteger(minMujeres) || minMujeres < 3 || minMujeres > 99) {
        return setAviso('Las edades van de 3 a 99 años.')
      }
      if (minMujeres < min) {
        return setAviso('La edad mínima para mujeres no puede ser menor que la mínima.')
      }
    }
    setAviso(null)
    const datos: CategoriaEntrada = {
      nombre: nombre.trim(),
      edad_min: min,
      edad_max: max,
      sexo: sexo === '' ? null : (sexo as 'F' | 'M'),
      edad_min_femenino: minMujeres,
    }
    guardar.mutate(
      { id: categoria?.id ?? null, datos },
      {
        onSuccess: () => {
          if (nueva) {
            setNombre('')
            setEdadMin('')
            setEdadMax('')
            setSexo('')
            setEdadMujeres('')
            onCreada?.()
          }
        },
      },
    )
  }

  return (
    <form
      className="formulario-admin fila-categoria"
      onSubmit={enviar}
      aria-label={nueva ? 'Nueva categoría' : `Categoría ${categoria.nombre}`}
    >
      <h4>{nueva ? 'Nueva categoría' : categoria.nombre}</h4>
      <label>
        Nombre
        <input value={nombre} maxLength={60} onChange={(e) => setNombre(e.target.value)} />
      </label>
      <label>
        Edad mínima
        <input
          type="number"
          min={3}
          max={99}
          value={edadMin}
          onChange={(e) => setEdadMin(e.target.value)}
        />
      </label>
      <label>
        Edad máxima
        <input
          type="number"
          min={3}
          max={99}
          value={edadMax}
          onChange={(e) => setEdadMax(e.target.value)}
        />
      </label>
      <label>
        Quiénes
        <select value={sexo} onChange={(e) => setSexo(e.target.value)}>
          {SEXOS.map((s) => (
            <option key={s.valor} value={s.valor}>
              {s.texto}
            </option>
          ))}
        </select>
      </label>
      <label>
        Edad mínima para mujeres (si es mixta)
        <input
          type="number"
          min={3}
          max={99}
          value={edadMujeres}
          disabled={sexo !== ''}
          placeholder="Opcional"
          onChange={(e) => setEdadMujeres(e.target.value)}
        />
      </label>
      <button
        type="submit"
        className={nueva ? 'boton' : 'boton boton-secundario'}
        disabled={guardar.isPending}
      >
        {nueva ? 'Crear categoría' : 'Guardar'}
      </button>
      {aviso && (
        <p role="alert" className="error">
          {aviso}
        </p>
      )}
      {guardar.error && (
        <p role="alert" className="error">
          {mensajeError(guardar.error)}
        </p>
      )}
      {guardar.isSuccess && <p role="status">Guardado.</p>}
    </form>
  )
}

export default function CategoriasAdmin() {
  const { data: categorias, isPending, isError, error } = useCategoriasAdmin()
  const [agregando, setAgregando] = useState(false)
  return (
    <div className="categorias-admin">
      <p className="nota">
        La edad se cuenta en la fecha de corte del periodo. Los cambios valen para las inscripciones
        nuevas; las ya hechas no cambian.
      </p>
      <div className="acciones-categorias">
        <button
          type="button"
          className="boton"
          aria-expanded={agregando}
          onClick={() => setAgregando((abierto) => !abierto)}
        >
          {agregando ? 'Cerrar nueva categoría' : 'Agregar categoría'}
        </button>
      </div>
      {isPending && <p role="status">Cargando…</p>}
      {isError && (
        <p role="alert" className="error">
          {mensajeError(error)}
        </p>
      )}
      {agregando && (
        <div className="nueva-categoria">
          <FormCategoria categoria={null} onCreada={() => setAgregando(false)} />
        </div>
      )}
      {categorias && categorias.length > 0 && (
        <div className="lista-categorias" aria-label="Categorías existentes">
          {categorias.map((c) => (
            // key con los datos: al guardar, el formulario arranca con los valores nuevos.
            <FormCategoria
              key={`${c.id}-${c.nombre}-${c.edad_min}-${c.edad_max}-${c.sexo}-${c.edad_min_femenino}`}
              categoria={c}
            />
          ))}
        </div>
      )}
    </div>
  )
}
