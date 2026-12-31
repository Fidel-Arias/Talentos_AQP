import { useMemo, useState, type FormEvent } from 'react'
import { formatoSoles, rangoHoras } from '../../lib/formato'
import { categoriasPara, edadAFecha } from '../inscripciones/categoria'
import {
  VERSION_CONSENTIMIENTO,
  VERSION_CONSENTIMIENTO_ADULTO,
} from '../inscripciones/consentimiento'
import { useOferta } from '../inscripciones/api'
import {
  TALLAS_UNIFORME,
  type Parentesco,
  type Plan,
  type Sexo,
  type TallaUniforme,
} from '../inscripciones/tipos'
import { mensajeError } from './errores'
import { useCrearInscripcionAdmin } from './api'
import type { InscripcionAdminNueva } from './tipos'

const planes: { valor: Plan; nombre: string }[] = [
  { valor: 'mensual', nombre: 'Mensual' },
  { valor: 'semestral', nombre: 'Semestral' },
  { valor: 'anual', nombre: 'Anual' },
]

export default function NuevaInscripcionAdmin({ onCreada }: { onCreada: () => void }) {
  const [nombres, setNombres] = useState('')
  const [apellidos, setApellidos] = useState('')
  const [correo, setCorreo] = useState('')
  const [telefono, setTelefono] = useState('')
  const [contrasena, setContrasena] = useState('')
  const [nombresAlumno, setNombresAlumno] = useState('')
  const [apellidosAlumno, setApellidosAlumno] = useState('')
  const [dni, setDni] = useState('')
  const [fechaNacimiento, setFechaNacimiento] = useState('')
  const [sexo, setSexo] = useState<Sexo | ''>('')
  const [franjaId, setFranjaId] = useState<number | null>(null)
  const [nivelId, setNivelId] = useState<number | null>(null)
  const [plan, setPlan] = useState<Plan>('mensual')
  const [tallaUniforme, setTallaUniforme] = useState<TallaUniforme | ''>('')
  const [parentesco, setParentesco] = useState<Parentesco | ''>('')
  const [acepta, setAcepta] = useState(false)
  const [resultado, setResultado] = useState<'pagada' | 'anulada'>('pagada')
  const [medio, setMedio] = useState<'efectivo' | 'yape_directo' | 'plin'>('efectivo')
  const [numeroOperacion, setNumeroOperacion] = useState('')
  const [fechaOperacion, setFechaOperacion] = useState('')
  const [motivoAnulacion, setMotivoAnulacion] = useState('')
  const [incompleta, setIncompleta] = useState(false)
  const oferta = useOferta()
  const crear = useCrearInscripcionAdmin()

  const edad =
    fechaNacimiento && oferta.data
      ? edadAFecha(fechaNacimiento, oferta.data.periodo.fecha_corte_edad)
      : null
  const adulto = edad !== null && edad >= 18
  const categorias = useMemo(
    () =>
      edad !== null && sexo && oferta.data
        ? categoriasPara(oferta.data.categorias, edad, sexo)
        : [],
    [edad, sexo, oferta.data],
  )
  const franjas = incompleta
    ? (oferta.data?.franjas ?? [])
    : (oferta.data?.franjas.filter((f) => categorias.some((c) => c.id === f.categoria_id)) ?? [])
  const franja = franjas.find((f) => f.id === franjaId)
  const niveles =
    oferta.data?.niveles.filter((n) =>
      franja?.horarios.some((h) => h.dias.codigo === n.dias.codigo),
    ) ?? []
  const planesDisponibles = oferta.data
    ? planes.filter((p) => p.valor === 'mensual' || oferta.data?.tarifas[p.valor] !== null)
    : []
  const totalCentimos = oferta.data
    ? oferta.data.tarifas.matricula +
      (oferta.data.tarifas[plan] ?? 0) +
      (tallaUniforme ? (oferta.data.tarifas.uniforme ?? 0) : 0)
    : 0

  function enviar(evento: FormEvent) {
    evento.preventDefault()
    if (!oferta.data || !franjaId || !nivelId) return
    if (!incompleta && (!sexo || edad === null || !acepta)) return
    const tieneDatoAlumno = Boolean(
      nombresAlumno.trim() || apellidosAlumno.trim() || dni || fechaNacimiento || sexo,
    )
    if (incompleta && !tieneDatoAlumno) return
    const parentescoFinal: Parentesco = adulto ? 'titular' : (parentesco as Parentesco)
    if (!incompleta && (!parentescoFinal || (resultado === 'anulada' && !motivoAnulacion.trim())))
      return
    const alumno: {
      nombres?: string
      apellidos?: string
      dni?: string
      fecha_nacimiento?: string
      sexo?: Sexo
    } = {}
    if (nombresAlumno.trim()) alumno.nombres = nombresAlumno.trim()
    if (apellidosAlumno.trim()) alumno.apellidos = apellidosAlumno.trim()
    if (dni) alumno.dni = dni
    if (fechaNacimiento) alumno.fecha_nacimiento = fechaNacimiento
    if (sexo) alumno.sexo = sexo
    const inscripcion: InscripcionAdminNueva = {
      alumno,
      franja_id: franjaId,
      nivel_id: nivelId,
      plan,
      talla_uniforme: tallaUniforme || null,
      ...(incompleta
        ? {}
        : {
            consentimiento: {
              parentesco: parentescoFinal,
              declara_representacion: true as const,
              version: adulto ? VERSION_CONSENTIMIENTO_ADULTO : VERSION_CONSENTIMIENTO,
            },
          }),
    }
    const apoderado =
      incompleta && !nombres.trim() && !apellidos.trim() && !correo && !telefono && !contrasena
        ? undefined
        : {
            nombres: nombres.trim(),
            apellidos: apellidos.trim(),
            correo,
            telefono,
            contrasena,
          }
    crear.mutate(
      {
        ...(apoderado ? { apoderado } : {}),
        inscripcion,
        incompleta,
        resultado,
        ...(resultado === 'pagada'
          ? {
              pago: {
                medio,
                numero_operacion: medio === 'efectivo' ? undefined : numeroOperacion,
                fecha_operacion: fechaOperacion,
                monto_centimos: totalCentimos,
              },
            }
          : { motivo_anulacion: motivoAnulacion.trim() }),
      },
      { onSuccess: onCreada },
    )
  }

  return (
    <form className="formulario-admin" aria-label="Registrar inscripción" onSubmit={enviar}>
      <h3>Crear cuenta y registrar inscripción</h3>
      <label className="opcion">
        <input
          type="checkbox"
          checked={incompleta}
          onChange={(e) => setIncompleta(e.target.checked)}
        />
        Registro especial incompleto
      </label>
      <fieldset className="seccion-formulario">
        <legend>Cuenta del apoderado o alumno titular</legend>
        <label className="campo-cuenta-nombres">
          Nombres
          <input
            required={!incompleta}
            maxLength={100}
            value={nombres}
            onChange={(e) => setNombres(e.target.value)}
          />
        </label>
        <label className="campo-cuenta-apellidos">
          Apellidos
          <input
            required={!incompleta}
            maxLength={100}
            value={apellidos}
            onChange={(e) => setApellidos(e.target.value)}
          />
        </label>
        <label className="campo-cuenta-correo">
          Correo
          <input
            required={!incompleta}
            type="email"
            maxLength={254}
            value={correo}
            onChange={(e) => setCorreo(e.target.value)}
          />
        </label>
        <label className="campo-cuenta-celular">
          Celular
          <input
            required={!incompleta}
            type="tel"
            pattern="\+?[0-9]{9,14}"
            value={telefono}
            onChange={(e) => setTelefono(e.target.value.replace(/[\s-]/g, ''))}
          />
        </label>
        <label className="campo-cuenta-contrasena">
          Contraseña inicial
          <input
            required={!incompleta}
            type="password"
            minLength={8}
            maxLength={128}
            autoComplete="new-password"
            value={contrasena}
            onChange={(e) => setContrasena(e.target.value)}
          />
        </label>
        <p className="nota">
          Entrega esta contraseña inicial a la familia. El sistema no envía correos de invitación.
        </p>
      </fieldset>

      {oferta.isPending && <p role="status">Cargando categorías y horarios…</p>}
      {oferta.isError && (
        <p role="alert" className="error">
          {mensajeError(oferta.error)}
        </p>
      )}
      {oferta.data && (
        <>
          {!oferta.data.periodo.inscripciones_abiertas && (
            <p role="alert" className="error">
              Las inscripciones están cerradas para este periodo.
            </p>
          )}
          <fieldset className="seccion-formulario">
            <legend>Datos del alumno</legend>
            <label className="campo-alumno-nombres">
              Nombres
              <input
                required={!incompleta}
                maxLength={100}
                value={nombresAlumno}
                onChange={(e) => setNombresAlumno(e.target.value)}
              />
            </label>
            <label className="campo-alumno-apellidos">
              Apellidos
              <input
                required={!incompleta}
                maxLength={100}
                value={apellidosAlumno}
                onChange={(e) => setApellidosAlumno(e.target.value)}
              />
            </label>
            <label className="campo-alumno-dni">
              DNI
              <input
                required={!incompleta}
                inputMode="numeric"
                maxLength={8}
                pattern="[0-9]{8}"
                value={dni}
                onChange={(e) => setDni(e.target.value.replace(/\D/g, ''))}
              />
            </label>
            <label className="campo-alumno-fecha">
              Fecha de nacimiento
              <input
                required={!incompleta}
                type="date"
                value={fechaNacimiento}
                onChange={(e) => {
                  setFechaNacimiento(e.target.value)
                  setFranjaId(null)
                  setNivelId(null)
                }}
              />
            </label>
            <label className="campo-alumno-sexo">
              Sexo
              <select
                required={!incompleta}
                value={sexo}
                onChange={(e) => {
                  setSexo(e.target.value as Sexo | '')
                  setFranjaId(null)
                  setNivelId(null)
                }}
              >
                <option value="">Selecciona</option>
                <option value="F">Mujer</option>
                <option value="M">Hombre</option>
              </select>
            </label>
            {edad !== null && <p className="edad-corte">Edad al corte del periodo: {edad} años.</p>}
            <label className="campo-alumno-franja">
              Franja
              <select
                required
                value={franjaId ?? ''}
                onChange={(e) => {
                  setFranjaId(Number(e.target.value) || null)
                  setNivelId(null)
                }}
              >
                <option value="">Selecciona sede y horario</option>
                {franjas.map((f) => {
                  const categoria = oferta.data?.categorias.find((c) => c.id === f.categoria_id)
                  const sede = oferta.data?.sedes.find((s) => s.id === f.sede_id)
                  return (
                    <option key={f.id} value={f.id} disabled={f.cupos_libres < 1}>
                      {sede?.nombre} · {categoria?.nombre} · {rangoHoras(f.hora_inicio, f.hora_fin)}{' '}
                      · {f.cupos_libres} cupos
                    </option>
                  )
                })}
              </select>
            </label>
            <label className="campo-alumno-nivel">
              Nivel y días
              <select
                required
                value={nivelId ?? ''}
                onChange={(e) => setNivelId(Number(e.target.value) || null)}
              >
                <option value="">Selecciona</option>
                {niveles.map((n) => {
                  const cupos =
                    franja?.horarios.find((h) => h.dias.codigo === n.dias.codigo)?.cupos_libres ?? 0
                  return (
                    <option key={n.id} value={n.id} disabled={cupos < 1}>
                      {n.nombre} · {n.dias.nombre} · {cupos} cupos
                    </option>
                  )
                })}
              </select>
            </label>
            <label className="campo-alumno-plan">
              Plan
              <select value={plan} onChange={(e) => setPlan(e.target.value as Plan)}>
                {planesDisponibles.map((p) => (
                  <option key={p.valor} value={p.valor}>
                    {p.nombre}
                  </option>
                ))}
              </select>
            </label>
            <label className="campo-alumno-uniforme">
              Uniforme
              <select
                value={tallaUniforme}
                onChange={(e) => setTallaUniforme(e.target.value as TallaUniforme | '')}
              >
                <option value="">Ya tiene uniforme</option>
                {TALLAS_UNIFORME.map((talla) => (
                  <option key={talla} value={talla}>
                    Comprar talla {talla}
                  </option>
                ))}
              </select>
            </label>
            <p className="total-inscripcion">Total: {formatoSoles(totalCentimos)}</p>
            {adulto ? (
              <p>El alumno tiene 18 años o más y acepta como titular de sus datos.</p>
            ) : (
              <label className="campo-alumno-parentesco">
                Parentesco
                <select
                  required={!incompleta}
                  value={parentesco}
                  onChange={(e) => setParentesco(e.target.value as Parentesco | '')}
                >
                  <option value="">Selecciona</option>
                  <option value="madre">Madre</option>
                  <option value="padre">Padre</option>
                  <option value="tutor">Tutor o tutora legal</option>
                </select>
              </label>
            )}
            <label className="opcion">
              <input
                type="checkbox"
                required={!incompleta}
                checked={acepta}
                onChange={(e) => setAcepta(e.target.checked)}
              />
              El apoderado o alumno titular leyó y aceptó el tratamiento de datos personales.
            </label>
          </fieldset>

          <fieldset className="seccion-formulario seccion-pago">
            <legend>Resultado y pago</legend>
            <label>
              Resultado
              <select
                value={resultado}
                onChange={(e) => setResultado(e.target.value as 'pagada' | 'anulada')}
              >
                <option value="pagada">Pagada</option>
                <option value="anulada">Anulada</option>
              </select>
            </label>
            {resultado === 'pagada' ? (
              <div className="datos-pago">
                <label>
                  Medio
                  <select
                    value={medio}
                    onChange={(e) =>
                      setMedio(e.target.value as 'efectivo' | 'yape_directo' | 'plin')
                    }
                  >
                    <option value="efectivo">Efectivo</option>
                    <option value="yape_directo">Yape</option>
                    <option value="plin">Plin</option>
                  </select>
                </label>
                {medio !== 'efectivo' && (
                  <label>
                    Código de operación
                    <input
                      required
                      inputMode="text"
                      minLength={6}
                      maxLength={20}
                      pattern="[A-Za-z0-9]{6,20}"
                      value={numeroOperacion}
                      onChange={(e) =>
                        setNumeroOperacion(e.target.value.replace(/[^A-Za-z0-9]/g, ''))
                      }
                    />
                  </label>
                )}
                <label>
                  Fecha de pago
                  <input
                    required
                    type="date"
                    value={fechaOperacion}
                    onChange={(e) => setFechaOperacion(e.target.value)}
                  />
                </label>
                <p>Se registrará como pago aprobado por {formatoSoles(totalCentimos)}.</p>
              </div>
            ) : (
              <label>
                Motivo de anulación
                <textarea
                  required
                  maxLength={300}
                  value={motivoAnulacion}
                  onChange={(e) => setMotivoAnulacion(e.target.value)}
                />
              </label>
            )}
          </fieldset>
          {crear.isError && (
            <p role="alert" className="error">
              {mensajeError(crear.error)}
            </p>
          )}
          <div className="acciones-registro">
            <button
              type="submit"
              className="boton"
              disabled={
                crear.isPending ||
                !oferta.data.periodo.inscripciones_abiertas ||
                (!incompleta && (!acepta || (!adulto && !parentesco)))
              }
            >
              {crear.isPending ? 'Guardando…' : 'Crear cuenta y registrar'}
            </button>
          </div>
        </>
      )}
    </form>
  )
}
