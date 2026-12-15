"""inscripciones: los adultos se inscriben por sí mismos y se activa Varones 18+

Decisión del equipo (15-dic-2026): los mayores de 18 (franja de noche, Don Bosco,
"Varones 18+") se inscriben en línea con su propia cuenta. No tienen representante:
aceptan el consentimiento como titulares de sus datos (versión 2027-01-A) y el
parentesco se guarda como "titular".

- consentimientos.parentesco admite "titular".
- La franja de Varones 18+, que la migración c3a8f1d64b27 dejó inactiva, se activa.

Revision ID: d5f2a7c9e831
Revises: c3a8f1d64b27
Create Date: 2026-12-15 21:00:00.000000
"""

from collections.abc import Sequence

from alembic import op

revision: str = "d5f2a7c9e831"
down_revision: str | None = "c3a8f1d64b27"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CATEGORIA = "Varones 18+"
RESTRICCION = "ck_consentimientos_parentesco"


def _parentescos(valores: str) -> None:
    op.execute(f"ALTER TABLE consentimientos DROP CONSTRAINT {RESTRICCION}")
    op.execute(
        f"ALTER TABLE consentimientos ADD CONSTRAINT {RESTRICCION}"
        f" CHECK (parentesco IN ({valores}))"
    )


def _fijar_activa(activa: bool) -> None:
    op.execute(
        f"UPDATE franjas SET activa = {'true' if activa else 'false'}"
        f" WHERE categoria_id IN (SELECT id FROM categorias WHERE nombre = '{CATEGORIA}')"
    )


def upgrade() -> None:
    _parentescos("'madre', 'padre', 'tutor', 'titular'")
    _fijar_activa(True)


def downgrade() -> None:
    # Solo se puede revertir si aún no hay consentimientos de titulares.
    _fijar_activa(False)
    _parentescos("'madre', 'padre', 'tutor'")
