import { useQueryClient } from '@tanstack/react-query'
import {
  useEffect,
  useRef,
  useState,
  type CSSProperties,
  type FormEvent,
  type ReactNode,
} from 'react'
import { Link, useSearchParams } from 'react-router'
import { formatoFecha, formatoSoles, rangoHoras } from '../../lib/formato'
import { useSesion } from '../auth/sesion'
import {
  useCrearInscripcion,
  useIniciarPago,
  useMisInscripciones,
  useOferta,
  useSugerencias,
} from './api'
import {
  categoriasPara,
  edadAFecha,
  edadMinimaAcademia,
  nombresCategorias,
  publicosCategorias,
} from './categoria'
import {
  TEXTO_CONSENTIMIENTO,
  TEXTO_CONSENTIMIENTO_ADULTO,
  VERSION_CONSENTIMIENTO,
  VERSION_CONSENTIMIENTO_ADULTO,
} from './consentimiento'
import AvisoPlazo, { AvisoAntesDeReservar } from './AvisoPlazo'
import {
  TALLAS_UNIFORME,
  type Franja,
  type Inscripcion,
  type Nivel,
  type Oferta,
  type Parentesco,
  type Plan,
  type Sexo,
  type TallaUniforme,
  type Tarifas,
} from './tipos'
import EnlaceWhatsapp from './EnlaceWhatsapp'
import { errorInscripcion, type ErrorInscripcion } from './errores'
import OpcionesDePago from './OpcionesDePago'

// VG-7 · P-05: asistente de inscripción (RF-03 a RF-09).
// Requiere sesión: el router lo envuelve con RutaProtegida (VG-25).

const TOTAL_PASOS = 5
const NOMBRES_PASOS = ['Alumno', 'Horario', 'Consentimiento', 'Uniforme', 'Pago'] as const
// Desde esta edad (a la fecha de corte) el alumno se inscribe él mismo, como titular.
const MAYORIA_DE_EDAD = 18
const PATRON_NOMBRE = /^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ' -]+$/

interface DatosAlumno {
  nombres: string
  apellidos: string
  dni: string
  fecha_nacimiento: string
  sexo: Sexo | ''
}

interface Eleccion {
  nivelId: number | null
  sedeId: number | null
  franjaId: number | null
  plan: Plan | null
}

/** Cupos de la franja para los días del nivel (cada nivel entrena en un grupo de días). */
/** Cupos de los días del nivel. Sin nivel aún, los del grupo de días con más cupos: el total
 * de la franja suma los dos grupos (L-M-V y M-J-S) y no es lo que puede usar un alumno. */
function cuposPara(franja: Franja, nivel: Nivel | undefined): number {
  if (!nivel) return Math.max(0, ...franja.horarios.map((h) => h.cupos_libres))
  return franja.horarios.find((h) => h.dias.codigo === nivel.dias.codigo)?.cupos_libres ?? 0
}

const textoCupos = (n: number) => (n <= 0 ? 'sin cupos' : n === 1 ? '1 cupo' : `${n} cupos`)

const ALUMNO_VACIO: DatosAlumno = {
  nombres: '',
  apellidos: '',
  dni: '',
  fecha_nacimiento: '',
  sexo: '',
}

const PLANES: { plan: Plan; nombre: string }[] = [
  { plan: 'mensual', nombre: 'Mensual' },
  { plan: 'semestral', nombre: 'Semestral' },
  { plan: 'anual', nombre: 'Anual' },
]

function AvisoError({ error }: { error: ErrorInscripcion | null }) {
  if (!error) return null
  return (
    <div role="alert" className="alerta-error">
      <p>{error.mensaje}</p>
      {error.accion === 'mis_inscripciones' && (
        <Link to="/mis-inscripciones">Ver mis inscripciones</Link>
      )}
      {/* Mensaje genérico: no lleva el DNI ni ningún dato del menor. */}
      {error.accion === 'contactar' && (
        <EnlaceWhatsapp mensaje="Hola, tuve un problema al inscribir a un alumno en la web de Talentos AQP y necesito ayuda." />
      )}
    </div>
  )
}

function Paso({
  numero,
  titulo,
  children,
}: {
  numero: number
  titulo: string
  children: ReactNode
}) {
  const encabezado = useRef<HTMLHeadingElement>(null)
  // Al cambiar de paso, el foco va al título (lectores de pantalla y teclado).
  useEffect(() => encabezado.current?.focus(), [numero])
  return (
    <section className="paso" aria-labelledby="titulo-paso">
      <p className="solo-lector">
        Paso {numero} de {TOTAL_PASOS}
      </p>
      {/* Indicador de pasos: qué falta y qué ya se hizo, de un vistazo. */}
      <ol
        className="pasos"
        aria-hidden="true"
        style={{ '--avance': (numero - 1) / (TOTAL_PASOS - 1) } as CSSProperties}
      >
        {NOMBRES_PASOS.map((nombre, i) => {
          const n = i + 1
          const estado = n < numero ? 'hecho' : n === numero ? 'actual' : 'pendiente'
          return (
            <li key={nombre} data-estado={estado}>
              <span className="pasos-numero">{estado === 'hecho' ? '✓' : n}</span>
              <span className="pasos-nombre">{nombre}</span>
            </li>
          )
        })}
      </ol>
      <h2 id="titulo-paso" ref={encabezado} tabIndex={-1}>
        {titulo}
      </h2>
      {children}
    </section>
  )
}

// --- Paso 1: alumno --------------------------------------------------------------

/** La edad más chica que acepta la academia: la de su categoría más chica (la editan en el panel). */
function edadMinima(oferta: Oferta): number {
  return edadMinimaAcademia(oferta.categorias)
}

function validarAlumno(datos: DatosAlumno, oferta: Oferta): Record<string, string> {
  const errores: Record<string, string> = {}
  for (const campo of ['nombres', 'apellidos'] as const) {
    const valor = datos[campo].trim()
    if (!valor) errores[campo] = 'Este dato es obligatorio.'
    else if (valor.length > 100) errores[campo] = 'Máximo 100 caracteres.'
    else if (!PATRON_NOMBRE.test(valor)) errores[campo] = 'Usa solo letras, espacios y tildes.'
  }
  if (!/^[0-9]{8}$/.test(datos.dni)) errores.dni = 'El DNI tiene 8 dígitos.'
  if (!datos.sexo) errores.sexo = 'Elige una opción.'
  if (!datos.fecha_nacimiento) {
    errores.fecha_nacimiento = 'Este dato es obligatorio.'
  } else {
    const edad = edadAFecha(datos.fecha_nacimiento, oferta.periodo.fecha_corte_edad)
    const minima = edadMinima(oferta)
    if (edad < minima) {
      errores.fecha_nacimiento = `La academia recibe alumnos desde los ${minima} años.`
    } else if (datos.sexo && categoriasPara(oferta.categorias, edad, datos.sexo).length === 0) {
      errores.sexo = 'No hay categoría disponible para esta edad.'
    }
  }
  return errores
}

function CampoTexto(props: {
  nombre: keyof DatosAlumno
  etiqueta: string
  valor: string
  error?: string
  onChange: (valor: string) => void
  inputMode?: 'numeric'
  maxLength?: number
  autoComplete?: string
  tipo?: string
}) {
  const idError = `error-${props.nombre}`
  return (
    <div className="campo">
      <label htmlFor={`campo-${props.nombre}`}>{props.etiqueta}</label>
      <input
        id={`campo-${props.nombre}`}
        name={props.nombre}
        type={props.tipo ?? 'text'}
        value={props.valor}
        inputMode={props.inputMode}
        maxLength={props.maxLength}
        autoComplete={props.autoComplete ?? 'off'}
        aria-invalid={Boolean(props.error)}
        aria-describedby={props.error ? idError : undefined}
        onChange={(e) => props.onChange(e.target.value)}
      />
      {props.error && (
        <small id={idError} className="error">
          {props.error}
        </small>
      )}
    </div>
  )
}

function PasoAlumno({
  oferta,
  inicial,
  onContinuar,
}: {
  oferta: Oferta
  inicial: DatosAlumno
  onContinuar: (datos: DatosAlumno) => void
}) {
  const [datos, setDatos] = useState(inicial)
  const [errores, setErrores] = useState<Record<string, string>>({})
  const cambiar = (campo: keyof DatosAlumno) => (valor: string) =>
    setDatos((d) => ({ ...d, [campo]: campo === 'dni' ? valor.replace(/\D/g, '') : valor }))

  const edad = datos.fecha_nacimiento
    ? edadAFecha(datos.fecha_nacimiento, oferta.periodo.fecha_corte_edad)
    : null
  const categorias =
    edad !== null && datos.sexo ? categoriasPara(oferta.categorias, edad, datos.sexo) : []

  function enviar(evento: FormEvent) {
    evento.preventDefault()
    const encontrados = validarAlumno(datos, oferta)
    setErrores(encontrados)
    if (Object.keys(encontrados).length === 0) {
      onContinuar({ ...datos, nombres: datos.nombres.trim(), apellidos: datos.apellidos.trim() })
    }
  }

  return (
    <Paso numero={1} titulo="Datos del alumno">
      <form className="formulario-paso" onSubmit={enviar} noValidate>
        <CampoTexto
          nombre="nombres"
          etiqueta="Nombres"
          valor={datos.nombres}
          error={errores.nombres}
          onChange={cambiar('nombres')}
          maxLength={100}
        />
        <CampoTexto
          nombre="apellidos"
          etiqueta="Apellidos"
          valor={datos.apellidos}
          error={errores.apellidos}
          onChange={cambiar('apellidos')}
          maxLength={100}
        />
        <CampoTexto
          nombre="dni"
          etiqueta="DNI"
          valor={datos.dni}
          error={errores.dni}
          onChange={cambiar('dni')}
          inputMode="numeric"
          maxLength={8}
        />
        <CampoTexto
          nombre="fecha_nacimiento"
          etiqueta="Fecha de nacimiento"
          tipo="date"
          valor={datos.fecha_nacimiento}
          error={errores.fecha_nacimiento}
          onChange={cambiar('fecha_nacimiento')}
        />
        <fieldset aria-invalid={Boolean(errores.sexo)}>
          <legend>Sexo</legend>
          {(
            [
              ['F', 'Mujer'],
              ['M', 'Hombre'],
            ] as const
          ).map(([valor, texto]) => (
            <label key={valor} className="opcion">
              <input
                type="radio"
                name="sexo"
                value={valor}
                checked={datos.sexo === valor}
                onChange={() => cambiar('sexo')(valor)}
              />
              {texto}
            </label>
          ))}
          {errores.sexo && <small className="error">{errores.sexo}</small>}
        </fieldset>

        {categorias.length > 0 && edad !== null && (
          <p className="info" role="status">
            Le corresponde: <strong>{nombresCategorias(categorias)}</strong> (edad al{' '}
            {formatoFecha(oferta.periodo.fecha_corte_edad)}: {edad} años)
            {publicosCategorias(categorias, oferta.categorias).map((texto) => (
              <small key={texto} className="publico">
                {texto}
              </small>
            ))}
          </p>
        )}

        <div className="acciones">
          <button type="submit" className="boton">
            Continuar
          </button>
        </div>
      </form>
    </Paso>
  )
}

// --- Paso 2: horario y plan ------------------------------------------------------

function PasoHorario({
  oferta,
  alumno,
  inicial,
  error,
  onAtras,
  onContinuar,
}: {
  oferta: Oferta
  alumno: DatosAlumno
  inicial: Eleccion
  error: ErrorInscripcion | null
  onAtras: () => void
  onContinuar: (eleccion: Eleccion) => void
}) {
  const sugerencias = useSugerencias(alumno.fecha_nacimiento, alumno.sexo)
  const [eleccion, setEleccion] = useState(inicial)
  const [sedeElegida, setSedeElegida] = useState<number | null>(null)
  const [aviso, setAviso] = useState<string | null>(null)

  const franjas = sugerencias.data?.franjas ?? []
  const niveles = [...oferta.niveles].sort((a, b) => a.orden - b.orden)
  const nivelElegido = niveles.find((n) => n.id === eleccion.nivelId)
  const franjaElegida = franjas.find((f) => f.id === eleccion.franjaId)
  const sedeId = sedeElegida ?? franjaElegida?.sede_id ?? eleccion.sedeId
  const sedes = oferta.sedes.filter((s) => franjas.some((f) => f.sede_id === s.id))
  const franjasSede = franjas
    .filter((f) => f.sede_id === sedeId)
    .sort((a, b) => a.hora_inicio.localeCompare(b.hora_inicio))

  function enviar(evento: FormEvent) {
    evento.preventDefault()
    if (!nivelElegido) return setAviso('Elige el nivel del alumno.')
    if (!franjaElegida) return setAviso('Elige una sede y una franja.')
    if (cuposPara(franjaElegida, nivelElegido) <= 0) {
      return setAviso('Esa franja no tiene cupos para este nivel. Elige otra franja.')
    }
    if (!eleccion.plan) return setAviso('Elige un plan.')
    onContinuar({ ...eleccion, sedeId: franjaElegida.sede_id })
  }

  return (
    <Paso numero={2} titulo="Horario y plan">
      <AvisoError error={error} />
      {sugerencias.isPending && <p role="status">Buscando franjas con cupo…</p>}
      {sugerencias.isError && (
        <div role="alert" className="alerta-error">
          <p>No pudimos cargar los horarios.</p>
          <button type="button" className="boton" onClick={() => void sugerencias.refetch()}>
            Reintentar
          </button>
        </div>
      )}
      {sugerencias.data && (
        <form className="formulario-paso" onSubmit={enviar} noValidate>
          <p className="info">
            Categoría:{' '}
            <strong>
              {sugerencias.data.categorias.length > 0
                ? nombresCategorias(sugerencias.data.categorias)
                : 'sin categoría'}
            </strong>
            {publicosCategorias(sugerencias.data.categorias, oferta.categorias).map((texto) => (
              <small key={texto} className="publico">
                {texto}
              </small>
            ))}
          </p>
          {franjas.length === 0 ? (
            <p className="alerta-error" role="alert">
              Por ahora no hay cupos para esta categoría. Vuelve a intentarlo más adelante o
              comunícate con la academia.
            </p>
          ) : (
            <>
              {/* El nivel decide los días de entrenamiento y, con ellos, el cupo. */}
              <fieldset>
                <legend>Nivel</legend>
                {niveles.map((nivel) => (
                  <label key={nivel.id} className="opcion opcion-doble">
                    <input
                      type="radio"
                      name="nivel"
                      checked={nivel.id === eleccion.nivelId}
                      onChange={() => setEleccion((e) => ({ ...e, nivelId: nivel.id }))}
                    />
                    <span>
                      {nivel.nombre}
                      <small>{nivel.dias.nombre}</small>
                    </span>
                  </label>
                ))}
                <small>
                  ¿No sabes cuál? Elige Básico. El primer día hay un examen de rendimiento y, si
                  corresponde otro nivel, la academia lo cambia.
                </small>
              </fieldset>
              <fieldset>
                <legend>Sede</legend>
                {sedes.map((sede) => (
                  <label key={sede.id} className="opcion">
                    <input
                      type="radio"
                      name="sede"
                      checked={sede.id === sedeId}
                      onChange={() => {
                        setSedeElegida(sede.id)
                        setEleccion((e) => ({ ...e, franjaId: null }))
                      }}
                    />
                    {sede.nombre}
                  </label>
                ))}
              </fieldset>
              {sedeId !== null && (
                <fieldset>
                  <legend>Franja</legend>
                  {franjasSede.map((franja) => {
                    const cupos = cuposPara(franja, nivelElegido)
                    return (
                      <label
                        key={franja.id}
                        className="opcion"
                        data-sin-cupos={nivelElegido !== undefined && cupos <= 0}
                      >
                        <input
                          type="radio"
                          name="franja"
                          checked={franja.id === eleccion.franjaId}
                          disabled={nivelElegido !== undefined && cupos <= 0}
                          onChange={() => setEleccion((e) => ({ ...e, franjaId: franja.id }))}
                        />
                        {rangoHoras(franja.hora_inicio, franja.hora_fin)} ·{' '}
                        {/* Con varias categorías (mañana y tarde) se dice a cuál es cada franja */}
                        {sugerencias.data.categorias.length > 1 &&
                          `${sugerencias.data.categorias.find((c) => c.id === franja.categoria_id)?.nombre} · `}
                        {nivelElegido ? textoCupos(cupos) : `hasta ${textoCupos(cupos)}`}
                      </label>
                    )
                  })}
                </fieldset>
              )}
              {nivelElegido && (
                <p className="nota">
                  Entrena {nivelElegido.dias.nombre.toLowerCase()}. Los cupos son los de esos días.
                </p>
              )}
            </>
          )}

          <fieldset>
            <legend>Plan</legend>
            {/* Solo se ofrecen los planes que ya tienen precio */}
            {PLANES.map(({ plan, nombre }) => {
              const monto = oferta.tarifas[plan]
              if (monto === null) return null
              return (
                <label key={plan} className="opcion">
                  <input
                    type="radio"
                    name="plan"
                    checked={eleccion.plan === plan}
                    onChange={() => setEleccion((e) => ({ ...e, plan }))}
                  />
                  {nombre} · {formatoSoles(monto)}
                </label>
              )
            })}
            <small>Además, la matrícula anual de {formatoSoles(oferta.tarifas.matricula)}.</small>
          </fieldset>

          {aviso && (
            <p role="alert" className="error">
              {aviso}
            </p>
          )}
          <div className="acciones">
            <button type="button" className="boton boton-secundario" onClick={onAtras}>
              Atrás
            </button>
            <button type="submit" className="boton" disabled={franjas.length === 0}>
              Continuar
            </button>
          </div>
        </form>
      )}
    </Paso>
  )
}

// --- Paso 3: consentimiento ------------------------------------------------------

function PasoConsentimiento({
  adulto,
  inicial,
  onAtras,
  onContinuar,
}: {
  /** 18 años o más: acepta él mismo (titular); no tiene apoderado. */
  adulto: boolean
  /** Quién ya aceptó, si se vuelve del paso siguiente; '' = aún nadie. */
  inicial: Parentesco | ''
  onAtras: () => void
  onContinuar: (parentesco: Parentesco) => void
}) {
  const { usuario } = useSesion()
  const [eleccion, setParentesco] = useState(inicial)
  const parentesco: Parentesco | '' = adulto ? 'titular' : eleccion
  const texto = adulto ? TEXTO_CONSENTIMIENTO_ADULTO : TEXTO_CONSENTIMIENTO
  const version = adulto ? VERSION_CONSENTIMIENTO_ADULTO : VERSION_CONSENTIMIENTO
  const [acepta, setAcepta] = useState(inicial !== '')

  function enviar(evento: FormEvent) {
    evento.preventDefault()
    if (parentesco && acepta) onContinuar(parentesco)
  }

  return (
    <Paso numero={3} titulo="Consentimiento de datos personales">
      <form className="formulario-paso" onSubmit={enviar}>
        {usuario && (
          // Los datos del apoderado salen de su cuenta: no se pide su DNI.
          <div className="info">
            <strong>{adulto ? 'Alumno titular de la cuenta:' : 'Apoderado:'}</strong>{' '}
            {usuario.nombres} {usuario.apellidos}
            <br />
            {usuario.correo}
            {usuario.telefono && ` · ${usuario.telefono}`}
          </div>
        )}
        {adulto ? (
          <p className="info">
            El alumno tiene 18 años o más: se inscribe él mismo con esta cuenta y acepta el
            tratamiento de sus datos.
          </p>
        ) : (
          <label>
            Soy su
            <select
              name="parentesco"
              value={eleccion}
              required
              onChange={(e) => setParentesco(e.target.value as Parentesco)}
            >
              <option value="" disabled>
                Elige una opción
              </option>
              <option value="madre">Madre</option>
              <option value="padre">Padre</option>
              <option value="tutor">Tutor o tutora legal</option>
            </select>
          </label>
        )}
        <details>
          <summary>Leer el tratamiento de datos personales (Ley 29733)</summary>
          <div className="texto-consentimiento">
            {texto.split('\n\n').map((parrafo) => (
              <p key={parrafo}>{parrafo}</p>
            ))}
            <small>Versión {version}</small>
          </div>
        </details>
        <label className="opcion">
          <input
            type="checkbox"
            name="consentimiento"
            checked={acepta}
            required
            onChange={(e) => setAcepta(e.target.checked)}
          />
          {adulto
            ? 'Soy el alumno, tengo 18 años o más y acepto el tratamiento de mis datos personales.'
            : 'Declaro ser su representante legal y acepto el tratamiento de sus datos personales.'}
        </label>
        <div className="acciones">
          <button type="button" className="boton boton-secundario" onClick={onAtras}>
            Atrás
          </button>
          <button type="submit" className="boton" disabled={!parentesco || !acepta}>
            Continuar
          </button>
        </div>
      </form>
    </Paso>
  )
}

// --- Paso 4: uniforme ------------------------------------------------------------

interface EleccionUniforme {
  compra: boolean | null // null: aún no responde
  talla: TallaUniforme | null
}

/** Pregunta si ya tiene uniforme y enseña cómo queda el total antes de reservar. Sin opción
 * marcada por defecto: nadie debe pagarlo, ni quedarse sin él, por no haberse fijado. */
function PasoUniforme({
  tarifas,
  plan,
  inicial,
  error,
  enviando,
  onAtras,
  onReservar,
}: {
  tarifas: Tarifas
  plan: Plan
  inicial: EleccionUniforme
  error: ErrorInscripcion | null
  enviando: boolean
  onAtras: (eleccion: EleccionUniforme) => void
  onReservar: (eleccion: EleccionUniforme) => void
}) {
  const [compra, setCompra] = useState(inicial.compra)
  const [talla, setTalla] = useState(inicial.talla)
  const [falta, setFalta] = useState(false)
  // El total definitivo lo calcula el servidor al reservar.
  const base = tarifas.matricula + (tarifas[plan] ?? 0)
  const uniforme = tarifas.uniforme ?? 0

  function enviar(evento: FormEvent) {
    evento.preventDefault()
    if (compra === null || (compra && !talla)) return setFalta(true)
    onReservar({ compra, talla })
  }

  return (
    <Paso numero={4} titulo="¿El alumno ya tiene el uniforme?">
      <AvisoError error={error} />
      <form className="formulario-paso" onSubmit={enviar} noValidate>
        <fieldset aria-describedby={falta && compra === null ? 'error-uniforme' : undefined}>
          <legend className="solo-lector">¿El alumno ya tiene el uniforme de la academia?</legend>
          {(
            [
              [false, 'Sí, ya lo tiene', 'No se agrega nada al pago'],
              [true, 'No, quiero comprarlo', `Se suman ${formatoSoles(uniforme)} a este pago`],
            ] as const
          ).map(([valor, texto, detalle]) => (
            <label key={texto} className="opcion opcion-doble">
              <input
                type="radio"
                name="uniforme"
                checked={compra === valor}
                disabled={valor && tarifas.uniforme === null}
                onChange={() => {
                  setCompra(valor)
                  setFalta(false)
                }}
              />
              <span>
                {texto}
                <small>{detalle}</small>
              </span>
            </label>
          ))}
          {falta && compra === null && (
            <small id="error-uniforme" role="alert" className="error">
              Elige una opción para continuar.
            </small>
          )}
        </fieldset>
        {compra && (
          <fieldset
            aria-describedby={
              falta && !talla ? 'recomendacion-talla error-talla' : 'recomendacion-talla'
            }
          >
            <legend>Talla del uniforme</legend>
            <p id="recomendacion-talla" className="info">
              Te recomendamos elegir una talla más grande que la que usa normalmente.
            </p>
            <div className="tallas">
              {TALLAS_UNIFORME.map((t) => (
                <label key={t} className="opcion">
                  <input
                    type="radio"
                    name="talla"
                    checked={talla === t}
                    onChange={() => setTalla(t)}
                  />
                  {t}
                </label>
              ))}
            </div>
            {falta && !talla && (
              <small id="error-talla" role="alert" className="error">
                Elige una talla para continuar.
              </small>
            )}
          </fieldset>
        )}
        <dl className="resumen" aria-live="polite">
          <dt>Matrícula y primer pago del plan</dt>
          <dd>{formatoSoles(base)}</dd>
          {compra && (
            <>
              <dt>Uniforme</dt>
              <dd>{formatoSoles(uniforme)}</dd>
            </>
          )}
          <dt className="total">Total a pagar</dt>
          <dd className="total">{formatoSoles(compra ? base + uniforme : base)}</dd>
        </dl>
        <AvisoAntesDeReservar />
        <div className="acciones">
          <button
            type="button"
            className="boton boton-secundario"
            disabled={enviando}
            onClick={() => onAtras({ compra, talla })}
          >
            Atrás
          </button>
          <button type="submit" className="boton" disabled={enviando}>
            {enviando ? 'Reservando…' : 'Reservar cupo'}
          </button>
        </div>
      </form>
    </Paso>
  )
}

// --- Paso 5: resumen y pago ------------------------------------------------------

export function ResumenInscripcion({ inscripcion }: { inscripcion: Inscripcion }) {
  const plan = PLANES.find((p) => p.plan === inscripcion.plan)?.nombre ?? inscripcion.plan
  return (
    <dl className="resumen">
      <dt>Alumno</dt>
      <dd>
        {inscripcion.alumno.nombres} {inscripcion.alumno.apellidos} · DNI{' '}
        {inscripcion.alumno.dni_enmascarado}
      </dd>
      <dt>Horario</dt>
      <dd>
        {inscripcion.sede} · {inscripcion.categoria} ·{' '}
        {rangoHoras(inscripcion.hora_inicio, inscripcion.hora_fin)}
      </dd>
      {inscripcion.nivel && (
        <>
          <dt>Nivel y días</dt>
          <dd>
            {inscripcion.nivel} · {inscripcion.dias}
          </dd>
        </>
      )}
      <dt>Primer día</dt>
      <dd>
        {formatoFecha(inscripcion.fecha_inicio)}, {inscripcion.hora_inicio} (examen de rendimiento)
      </dd>
      <dt>Matrícula anual</dt>
      <dd>{formatoSoles(inscripcion.monto_matricula_centimos)}</dd>
      <dt>Plan {plan.toLowerCase()}</dt>
      <dd>{formatoSoles(inscripcion.monto_plan_centimos)}</dd>
      {inscripcion.monto_uniforme_centimos > 0 && (
        <>
          <dt>
            Compra de uniforme
            {inscripcion.talla_uniforme && ` (talla ${inscripcion.talla_uniforme})`}
          </dt>
          <dd>{formatoSoles(inscripcion.monto_uniforme_centimos)}</dd>
        </>
      )}
      <dt className="total">Total a pagar</dt>
      <dd className="total">{formatoSoles(inscripcion.monto_total_centimos)}</dd>
    </dl>
  )
}

export function BotonPagar({ inscripcion }: { inscripcion: Inscripcion }) {
  const pago = useIniciarPago()
  const error = pago.isError ? errorInscripcion(pago.error) : null
  return (
    <>
      <AvisoError error={error} />
      <button
        type="button"
        className="boton"
        disabled={pago.isPending || pago.isSuccess}
        onClick={() => pago.mutate(inscripcion.id)}
      >
        {pago.isPending || pago.isSuccess
          ? 'Abriendo Mercado Pago…'
          : `Pagar ${formatoSoles(inscripcion.monto_total_centimos)}`}
      </button>
    </>
  )
}

function PasoResumen({ inscripcion: creada }: { inscripcion: Inscripcion }) {
  // Al subir la captura se actualiza la lista: de ahí sale el nuevo plazo.
  const { data } = useMisInscripciones()
  const inscripcion = data?.find((i) => i.id === creada.id) ?? creada
  return (
    <Paso numero={5} titulo="Resumen y pago">
      <AvisoPlazo inscripcion={inscripcion} />
      <ResumenInscripcion inscripcion={inscripcion} />
      <OpcionesDePago inscripcion={inscripcion} enResumen />
      <p>
        <Link to="/mis-inscripciones">Ir a Mis inscripciones</Link>
      </p>
    </Paso>
  )
}

// --- Asistente -------------------------------------------------------------------

export default function InscripcionPage() {
  const [params] = useSearchParams()
  const franjaDeLaOferta = Number(params.get('franja')) || null
  const queryClient = useQueryClient()

  const oferta = useOferta()
  // La dirección decide hacia dónde se desliza el paso nuevo (adelante o atrás).
  const [{ paso, direccion }, setNavegacion] = useState({ paso: 1, direccion: 'adelante' })
  const setPaso = (siguiente: number) =>
    setNavegacion((actual) => ({
      paso: siguiente,
      direccion: siguiente >= actual.paso ? 'adelante' : 'atras',
    }))
  const [alumno, setAlumno] = useState<DatosAlumno>(ALUMNO_VACIO)
  const [eleccion, setEleccion] = useState<Eleccion>({
    nivelId: null,
    sedeId: null,
    franjaId: franjaDeLaOferta,
    plan: null,
  })
  const [parentesco, setParentesco] = useState<Parentesco | ''>('')
  const [uniforme, setUniforme] = useState<EleccionUniforme>({ compra: null, talla: null })
  const [error, setError] = useState<ErrorInscripcion | null>(null)

  const crear = useCrearInscripcion()

  function reservar(elegido: EleccionUniforme) {
    if (!parentesco) return
    setUniforme(elegido)
    setError(null)
    crear.mutate(
      {
        alumno: { ...alumno, sexo: alumno.sexo as Sexo },
        franja_id: eleccion.franjaId!,
        nivel_id: eleccion.nivelId!,
        plan: eleccion.plan!,
        talla_uniforme: elegido.compra ? elegido.talla : null,
        consentimiento: {
          parentesco,
          declara_representacion: true,
          version:
            parentesco === 'titular' ? VERSION_CONSENTIMIENTO_ADULTO : VERSION_CONSENTIMIENTO,
        },
      },
      {
        onSuccess: () => setPaso(5),
        onError: (e) => {
          const traducido = errorInscripcion(e)
          setError(traducido)
          if (traducido.accion === 'volver_horario') {
            // Vuelve al paso 2 con las franjas actualizadas.
            void queryClient.invalidateQueries({ queryKey: ['sugerencias'] })
            // Se conserva la sede y el plan; solo se pide otra franja.
            setEleccion((el) => ({ ...el, franjaId: null }))
            setPaso(2)
          }
        },
      },
    )
  }

  if (oferta.isPending) return <p role="status">Cargando…</p>
  if (oferta.isError) {
    return (
      <div role="alert" className="alerta-error">
        <p>No pudimos conectar. Revisa tu internet e inténtalo de nuevo.</p>
        <button type="button" className="boton" onClick={() => void oferta.refetch()}>
          Reintentar
        </button>
      </div>
    )
  }
  if (!oferta.data.periodo.inscripciones_abiertas) {
    return (
      <section>
        <h1>Inscripción</h1>
        <p>Las inscripciones {oferta.data.periodo.nombre} aún no están abiertas.</p>
      </section>
    )
  }

  return (
    <div className="asistente" data-direccion={direccion}>
      <h1>Inscripción {oferta.data.periodo.nombre}</h1>
      {paso === 1 && (
        <PasoAlumno
          oferta={oferta.data}
          inicial={alumno}
          onContinuar={(datos) => {
            // Con otra edad cambia quién acepta y qué texto: se vuelve a pedir.
            if (datos.fecha_nacimiento !== alumno.fecha_nacimiento) setParentesco('')
            setAlumno(datos)
            setError(null)
            setPaso(2)
          }}
        />
      )}
      {paso === 2 && (
        <PasoHorario
          oferta={oferta.data}
          alumno={alumno}
          inicial={eleccion}
          error={error}
          onAtras={() => setPaso(1)}
          onContinuar={(nueva) => {
            setEleccion(nueva)
            setError(null)
            setPaso(3)
          }}
        />
      )}
      {paso === 3 && (
        <PasoConsentimiento
          adulto={
            edadAFecha(alumno.fecha_nacimiento, oferta.data.periodo.fecha_corte_edad) >=
            MAYORIA_DE_EDAD
          }
          inicial={parentesco}
          onAtras={() => setPaso(2)}
          onContinuar={(quien) => {
            setParentesco(quien)
            setError(null)
            setPaso(4)
          }}
        />
      )}
      {paso === 4 && eleccion.plan && (
        <PasoUniforme
          tarifas={oferta.data.tarifas}
          plan={eleccion.plan}
          inicial={uniforme}
          error={error}
          enviando={crear.isPending}
          onAtras={(elegido) => {
            setUniforme(elegido)
            setPaso(3)
          }}
          onReservar={reservar}
        />
      )}
      {paso === 5 && crear.data && <PasoResumen inscripcion={crear.data} />}
    </div>
  )
}
