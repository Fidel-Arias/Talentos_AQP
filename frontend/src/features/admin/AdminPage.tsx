import { useState } from 'react'
import CategoriasAdmin from './CategoriasAdmin'
import FranjasAdmin from './FranjasAdmin'
import InscripcionesAdmin from './InscripcionesAdmin'
import PeriodoAdmin from './PeriodoAdmin'
import TarifasAdmin from './TarifasAdmin'

// VG-11 · P-13, P-14 y P-15 (parcial): panel mínimo para el propietario y las secretarias.
// Pensado para PC. La ruta /admin exige el rol admin (RutaProtegida).

const PESTANAS = {
  inscripciones: 'Inscripciones',
  precios: 'Precios',
  franjas: 'Franjas',
  edades: 'Edades',
  periodo: 'Periodo',
} as const
type Pestana = keyof typeof PESTANAS

export default function AdminPage() {
  const [pestana, setPestana] = useState<Pestana>('inscripciones')

  return (
    <section className="admin">
      <h1>Panel administrativo</h1>
      <div role="tablist" aria-label="Secciones del panel" className="pestanas">
        {(Object.keys(PESTANAS) as Pestana[]).map((clave) => (
          <button
            key={clave}
            type="button"
            role="tab"
            aria-selected={pestana === clave}
            onClick={() => setPestana(clave)}
          >
            {PESTANAS[clave]}
          </button>
        ))}
      </div>
      <div key={pestana} role="tabpanel" aria-label={PESTANAS[pestana]} className="panel-cambio">
        {pestana === 'inscripciones' && <InscripcionesAdmin />}
        {pestana === 'precios' && <TarifasAdmin />}
        {pestana === 'franjas' && <FranjasAdmin />}
        {pestana === 'edades' && <CategoriasAdmin />}
        {pestana === 'periodo' && <PeriodoAdmin />}
      </div>
    </section>
  )
}
