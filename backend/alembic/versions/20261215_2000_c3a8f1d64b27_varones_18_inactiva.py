"""inscripciones: la franja de Varones 18+ queda inactiva hasta que el cliente decida

La franja de la noche (Don Bosco, 18:00-19:30, categoría "Varones 18+") viene del afiche,
pero hoy no puede recibir inscripciones reales:
- el formulario web solo acepta alumnos de 6 a 17 años, y
- el consentimiento exige que un padre, madre o tutor declare ser representante legal de
  un menor; un adulto no tiene representante.

Está pendiente con el cliente si los adultos se inscriben por sí mismos y con qué
consentimiento. Mientras tanto la franja existe en el catálogo (con sus horarios y canchas)
pero no se ofrece; el servicio además rechaza a los mayores de edad (MAYOR_DE_EDAD). Cuando
el cliente decida, se activa desde el panel o con una migración nueva.

Revision ID: c3a8f1d64b27
Revises: 9e4c2b7a5d13
Create Date: 2026-12-15 20:00:00.000000
"""

from collections.abc import Sequence

from alembic import op

revision: str = "c3a8f1d64b27"
down_revision: str | None = "9e4c2b7a5d13"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CATEGORIA = "Varones 18+"


def _fijar_activa(activa: bool) -> None:
    op.execute(
        f"UPDATE franjas SET activa = {'true' if activa else 'false'}"
        f" WHERE categoria_id IN (SELECT id FROM categorias WHERE nombre = '{CATEGORIA}')"
    )


def upgrade() -> None:
    _fijar_activa(False)


def downgrade() -> None:
    # Antes de esta migración la franja nacía activa (default de la columna).
    _fijar_activa(True)
