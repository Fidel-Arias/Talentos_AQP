import { useEffect, useState } from 'react'
import { Link, NavLink, Outlet, ScrollRestoration, useLocation, useNavigate } from 'react-router'
import { useSesion } from '../features/auth/sesion'
import { useSitio } from '../features/inscripciones/api'
import EnlaceWhatsapp from '../features/inscripciones/EnlaceWhatsapp'
import WhatsappFlotante from '../features/inscripciones/WhatsappFlotante'

// Título de la pestaña según la página (sin prefijo técnico ni nombres de ruta).
const TITULOS: [string, string][] = [
  ['/matricula', 'Matrícula'],
  ['/mis-inscripciones', 'Mis inscripciones'],
  ['/login', 'Ingresar'],
  ['/registro', 'Crear cuenta'],
  ['/admin', 'Panel administrativo'],
  ['/pago', 'Resultado del pago'],
]

function useTituloDePagina() {
  const { pathname } = useLocation()
  useEffect(() => {
    const titulo =
      pathname === '/'
        ? null
        : (TITULOS.find(([ruta]) => pathname.startsWith(ruta))?.[1] ?? 'Página no encontrada')
    document.title = titulo
      ? `${titulo} · Talentos AQP`
      : 'Talentos AQP · Academia de vóley en Arequipa'
  }, [pathname])
}

function MenuSesion() {
  const { usuario, cargando, cerrarSesion } = useSesion()
  const navigate = useNavigate()

  if (cargando) return null
  if (!usuario) {
    return (
      <>
        <NavLink to="/login">Ingresar</NavLink>
        <NavLink to="/registro">Crear cuenta</NavLink>
      </>
    )
  }
  return (
    <>
      {usuario.rol === 'admin' ? (
        <NavLink to="/admin">Panel administrativo</NavLink>
      ) : (
        <NavLink to="/mis-inscripciones">Mis inscripciones</NavLink>
      )}
      <span className="usuario">
        <span className="inicial" aria-hidden="true">
          {usuario.nombres.charAt(0)}
        </span>
        {usuario.nombres}
      </span>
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

function Cabecera() {
  const { pathname } = useLocation()
  // "Matricular" es la acción de las familias; el admin no la necesita en la cabecera
  const { usuario } = useSesion()
  const esAdmin = usuario?.rol === 'admin'
  // El menú del celular queda abierto solo en la página donde se abrió:
  // al navegar se cierra solo. También se cierra con Escape.
  const [abiertoEn, setAbiertoEn] = useState<string | null>(null)
  const abierto = abiertoEn === pathname
  useEffect(() => {
    if (!abierto) return
    const cerrar = (e: KeyboardEvent) => e.key === 'Escape' && setAbiertoEn(null)
    window.addEventListener('keydown', cerrar)
    return () => window.removeEventListener('keydown', cerrar)
  }, [abierto])

  return (
    <header className="cabecera" data-abierto={abierto}>
      <Link to="/" className="marca">
        {/* El nombre ya está como texto: el escudo es decorativo (alt vacío). */}
        <img src="/escudo.png" alt="" width="44" height="44" />
        Talentos AQP
      </Link>
      {!esAdmin && (
        <Link to="/matricula" className="boton boton-matricular">
          Matricular
        </Link>
      )}
      <button
        type="button"
        className="boton-menu"
        aria-expanded={abierto}
        aria-controls="menu-principal"
        onClick={() => setAbiertoEn(abierto ? null : pathname)}
      >
        <span className="solo-lector">{abierto ? 'Cerrar menú' : 'Abrir menú'}</span>
        <span className="icono-menu" aria-hidden="true" />
      </button>
      <nav id="menu-principal" aria-label="Principal">
        <MenuSesion />
      </nav>
    </header>
  )
}

const ANIO = new Date().getFullYear()

/** Columna "Contacto" del pie: solo existe si la academia configuró su WhatsApp. */
function ContactoPie() {
  const { data } = useSitio()
  if (!data?.whatsapp) return null
  return (
    <div className="pie-contacto">
      <h2>Contacto</h2>
      <EnlaceWhatsapp
        className="enlace-pie"
        mensaje="Hola, quisiera información sobre la academia Talentos AQP."
      />
    </div>
  )
}

function Pie() {
  return (
    <footer className="pie">
      <div className="pie-columnas">
        <div className="pie-marca">
          <img src="/escudo.png" alt="" width="56" height="56" />
          <p>
            <strong>C.D. Talentos Arequipa</strong>
            <br />
            Academia de vóley para niños y señoritas
          </p>
        </div>
        <div>
          <h2>Sedes</h2>
          <ul>
            <li>Don Bosco: Don Bosco 405, Cercado</li>
            <li>Cayma: Calle Los Arces 400, Colegio Rey de Reyes</li>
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
        <ContactoPie />
      </div>
      <div className="pie-legal">
        <small>© {ANIO} C.D. Talentos Arequipa. Arequipa, Perú.</small>
      </div>
    </footer>
  )
}

export default function Layout() {
  useTituloDePagina()
  const { pathname } = useLocation()
  return (
    <>
      {/* Al cambiar de página se vuelve arriba (y al retroceder, a donde estaba). */}
      <ScrollRestoration />
      <Cabecera />
      {/* key: cada página nueva entra con una transición suave (ver "Movimiento" en el CSS). */}
      <main key={pathname} className="contenido">
        <Outlet />
      </main>
      <Pie />
      {/* En el panel trabaja la academia: no necesita escribirse a sí misma. */}
      {!pathname.startsWith('/admin') && <WhatsappFlotante />}
    </>
  )
}
