import { Link } from 'react-router'

// VG-6: landing y oferta pública. Consumirá GET /api/v1/inscripciones/oferta.
export default function OfertaPage() {
  return (
    <section>
      <h1>Academia de vóley Talentos AQP</h1>
      <p>Sedes Don Bosco y Cayma. Matrícula anual S/ 30 · Mensualidad S/ 170.</p>
      <p>
        <Link to="/matricula" className="boton">
          Matricular
        </Link>
      </p>
    </section>
  )
}
