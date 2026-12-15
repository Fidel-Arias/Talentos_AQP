import { useState, type FormEvent } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router'
import { leerError } from './errores'
import { useSesion, type DatosRegistro } from './sesion'

const CAMPOS: {
  nombre: keyof DatosRegistro
  etiqueta: string
  tipo: string
  autoComplete: string
  ayuda?: string
}[] = [
  { nombre: 'nombres', etiqueta: 'Nombres', tipo: 'text', autoComplete: 'given-name' },
  { nombre: 'apellidos', etiqueta: 'Apellidos', tipo: 'text', autoComplete: 'family-name' },
  { nombre: 'correo', etiqueta: 'Correo', tipo: 'email', autoComplete: 'email' },
  {
    nombre: 'telefono',
    etiqueta: 'Celular',
    tipo: 'tel',
    autoComplete: 'tel',
    ayuda: '9 dígitos, por ejemplo 987654321',
  },
  {
    nombre: 'contrasena',
    etiqueta: 'Contraseña',
    tipo: 'password',
    autoComplete: 'new-password',
    ayuda: 'Mínimo 8 caracteres',
  },
]

export default function RegistroPage() {
  const { usuario, registrar } = useSesion()
  const navigate = useNavigate()
  const ubicacion = useLocation()
  const destino = (ubicacion.state as { desde?: string } | null)?.desde ?? '/'

  const [error, setError] = useState<string | null>(null)
  const [errores, setErrores] = useState<Record<string, string>>({})
  const [enviando, setEnviando] = useState(false)

  if (usuario && !enviando) return <Navigate to={destino} replace />

  async function enviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault()
    const formulario = new FormData(evento.currentTarget)
    const datos = Object.fromEntries(
      CAMPOS.map(({ nombre }) => [nombre, String(formulario.get(nombre) ?? '')]),
    ) as unknown as DatosRegistro
    setEnviando(true)
    setError(null)
    setErrores({})
    try {
      await registrar(datos)
      navigate(destino, { replace: true })
    } catch (e) {
      const { mensaje, campos } = leerError(e)
      setError(mensaje)
      setErrores(campos)
      setEnviando(false)
    }
  }

  return (
    <section className="formulario">
      <h1>Crear cuenta</h1>
      <p>Crea tu cuenta de apoderado para inscribir a tus hijos.</p>
      <form onSubmit={enviar}>
        {CAMPOS.map((campo) => (
          <label key={campo.nombre}>
            {campo.etiqueta}
            <input
              name={campo.nombre}
              type={campo.tipo}
              autoComplete={campo.autoComplete}
              minLength={campo.nombre === 'contrasena' ? 8 : undefined}
              aria-invalid={Boolean(errores[campo.nombre])}
              required
            />
            {(errores[campo.nombre] ?? campo.ayuda) && (
              <small className={errores[campo.nombre] ? 'error' : undefined}>
                {errores[campo.nombre] ?? campo.ayuda}
              </small>
            )}
          </label>
        ))}
        {error && (
          <p role="alert" className="error">
            {error}
          </p>
        )}
        <button type="submit" className="boton" disabled={enviando}>
          {enviando ? 'Creando cuenta…' : 'Crear cuenta'}
        </button>
      </form>
      <p>
        ¿Ya tienes cuenta?{' '}
        <Link to="/login" state={ubicacion.state}>
          Inicia sesión
        </Link>
      </p>
    </section>
  )
}
