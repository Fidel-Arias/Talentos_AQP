import { Link } from 'react-router'

export default function NoEncontradoPage() {
  return (
    <section className="no-encontrado">
      <p className="codigo-error" aria-hidden="true">
        404
      </p>
      <h1>Página no encontrada</h1>
      <p>El enlace está mal escrito o la página ya no existe.</p>
      <p>
        <Link to="/" className="boton">
          Volver al inicio
        </Link>
      </p>
    </section>
  )
}
