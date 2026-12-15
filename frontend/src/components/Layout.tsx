import { Link, Outlet, useNavigate } from 'react-router'
import { useQuery } from '@tanstack/react-query'
import { apiGet } from '../api/client'
import { useSesion } from '../features/auth/sesion'

function EstadoApi() {
  const { isSuccess, isError } = useQuery({
    queryKey: ['health'],
    queryFn: () => apiGet<{ estado: string }>('/health'),
  })
  const texto = isSuccess ? 'API conectada' : isError ? 'API sin conexión' : 'Conectando…'
  return <small className="estado-api">{texto}</small>
}

function MenuSesion() {
  const { usuario, cargando, cerrarSesion } = useSesion()
  const navigate = useNavigate()

  if (cargando) return null
  if (!usuario) {
    return (
      <>
        <Link to="/login">Ingresar</Link>
        <Link to="/registro">Crear cuenta</Link>
      </>
    )
  }
  return (
    <>
      <Link to="/mis-inscripciones">Mis inscripciones</Link>
      {usuario.rol === 'admin' && <Link to="/admin">Panel</Link>}
      <span className="usuario">{usuario.nombres}</span>
      <button
        type="button"
        className="enlace"
        onClick={() => void cerrarSesion().finally(() => navigate('/'))}
      >
        Salir
      </button>
    </>
  )
}

export default function Layout() {
  return (
    <>
      <header className="cabecera">
        <Link to="/" className="marca">
          {/* El nombre ya está como texto: el escudo es decorativo (alt vacío). */}
          <img src="/escudo.png" alt="" width="117" height="168" />
          Talentos AQP
        </Link>
        <nav aria-label="Principal">
          <MenuSesion />
          <Link to="/matricula" className="boton">
            Matricular
          </Link>
        </nav>
      </header>
      <main className="contenido">
        <Outlet />
      </main>
      <footer className="pie">
        <p>Talentos AQP · Academia de vóley · Arequipa, Perú</p>
        <EstadoApi />
      </footer>
    </>
  )
}
