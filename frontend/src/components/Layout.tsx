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
          <img src="/escudo.webp" alt="" width="34" height="48" />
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
        <div className="pie-columnas">
          <div className="pie-marca">
            <img src="/escudo.svg" alt="" width="56" height="80" />
            <p>
              <strong>C.D. Talentos Arequipa</strong>
              <br />
              Academia de vóley para niños y señoritas
            </p>
          </div>
          <div>
            <h2>Sedes</h2>
            <ul>
              <li>Don Bosco</li>
              <li>Cayma</li>
            </ul>
          </div>
          <nav aria-label="Pie de página">
            <h2>Accesos</h2>
            <ul>
              <li>
                <Link to="/matricula">Matricular</Link>
              </li>
              <li>
                <Link to="/mis-inscripciones">Mis inscripciones</Link>
              </li>
              <li>
                <Link to="/login">Ingresar</Link>
              </li>
            </ul>
          </nav>
        </div>
        <div className="pie-legal">
          <small>© {new Date().getFullYear()} C.D. Talentos Arequipa · Arequipa, Perú</small>
          {/* El estado de la API solo sirve al equipo: no se muestra en producción. */}
          {import.meta.env.DEV && <EstadoApi />}
        </div>
      </footer>
    </>
  )
}
