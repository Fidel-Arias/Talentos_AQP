import { useState, type FormEvent } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router'
import { leerError } from './errores'
import { useSesion } from './sesion'

export default function LoginPage() {
  const { usuario, iniciarSesion } = useSesion()
  const navigate = useNavigate()
  const ubicacion = useLocation()
  const destino = (ubicacion.state as { desde?: string } | null)?.desde ?? '/'

  const [error, setError] = useState<string | null>(null)
  const [enviando, setEnviando] = useState(false)

  if (usuario && !enviando) return <Navigate to={destino} replace />

  async function enviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault()
    const datos = new FormData(evento.currentTarget)
    setEnviando(true)
    setError(null)
    try {
      await iniciarSesion(String(datos.get('correo')), String(datos.get('contrasena')))
      navigate(destino, { replace: true })
    } catch (e) {
      setError(leerError(e).mensaje)
      setEnviando(false)
    }
  }

  return (
    <section className="formulario">
      <h1>Iniciar sesión</h1>
      <form onSubmit={enviar}>
        <label>
          Correo
          <input name="correo" type="email" autoComplete="email" required />
        </label>
        <label>
          Contraseña
          <input name="contrasena" type="password" autoComplete="current-password" required />
        </label>
        {error && (
          <p role="alert" className="error">
            {error}
          </p>
        )}
        <button type="submit" className="boton" disabled={enviando}>
          {enviando ? 'Ingresando…' : 'Ingresar'}
        </button>
      </form>
      <p>
        ¿No tienes cuenta?{' '}
        <Link to="/registro" state={ubicacion.state}>
          Crear cuenta
        </Link>
      </p>
    </section>
  )
}
