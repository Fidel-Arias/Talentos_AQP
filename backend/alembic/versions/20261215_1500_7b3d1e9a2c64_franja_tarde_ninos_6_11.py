"""inscripciones: franja de la tarde, niños de 6 a 11 años (VG-12)

Respuesta del cliente (fuente E-02): niños de 6 a 11 años, de 13:30 a 15:00.
Según E-01.7 y E-01.8, la tarde es solo en Don Bosco y usa sus 4 canchas.

- La categoría nueva se superpone en edad con "Niños 5–9" y "Niños 10–12" de la mañana:
  un niño de 6 a 11 años puede elegir mañana o tarde (las sugerencias devuelven todas
  las categorías que le corresponden).
- Igual que la mañana: un horario por grupo de días (LMV y MJS) según el nivel.
- Capacidad: 2 horarios x 4 canchas x 15 = 120 cupos de tarde.

Revision ID: 7b3d1e9a2c64
Revises: 5c2e7a9d1f40
Create Date: 2026-12-15 15:00:00.000000
"""

from collections.abc import Sequence

from alembic import op

revision: str = "7b3d1e9a2c64"
down_revision: str | None = "5c2e7a9d1f40"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CATEGORIA = "Niños 6–11"
SEDE = "Don Bosco"
INICIO, FIN = "13:30", "15:00"


def upgrade() -> None:
    op.execute(
        "INSERT INTO categorias (nombre, edad_min, edad_max, sexo)"
        f" VALUES ('{CATEGORIA}', 6, 11, NULL)"
    )
    op.execute(
        "INSERT INTO franjas (sede_id, categoria_id, hora_inicio, hora_fin)"
        f" SELECT s.id, c.id, '{INICIO}', '{FIN}' FROM sedes s, categorias c"
        f" WHERE s.nombre = '{SEDE}' AND c.nombre = '{CATEGORIA}'"
    )
    # Un horario por grupo de días (LMV y MJS), cada uno con todas las canchas de la sede.
    op.execute(
        "INSERT INTO horarios (franja_id, grupo_dias_id)"
        " SELECT f.id, g.id FROM franjas f"
        " JOIN categorias c ON c.id = f.categoria_id"
        " CROSS JOIN grupos_dias g"
        f" WHERE c.nombre = '{CATEGORIA}'"
    )
    op.execute(
        "INSERT INTO horarios_canchas (horario_id, cancha_id)"
        " SELECT h.id, ca.id FROM horarios h"
        " JOIN franjas f ON f.id = h.franja_id"
        " JOIN categorias c ON c.id = f.categoria_id"
        " JOIN canchas ca ON ca.sede_id = f.sede_id"
        f" WHERE c.nombre = '{CATEGORIA}'"
    )


def downgrade() -> None:
    # Solo se puede revertir si aún no hay inscripciones en la franja de la tarde.
    filtro = (
        "SELECT f.id FROM franjas f JOIN categorias c ON c.id = f.categoria_id"
        f" WHERE c.nombre = '{CATEGORIA}'"
    )
    op.execute(
        "DELETE FROM horarios_canchas WHERE horario_id IN"
        f" (SELECT id FROM horarios WHERE franja_id IN ({filtro}))"
    )
    op.execute(f"DELETE FROM horarios WHERE franja_id IN ({filtro})")
    op.execute(f"DELETE FROM franjas WHERE id IN ({filtro})")
    op.execute(f"DELETE FROM categorias WHERE nombre = '{CATEGORIA}'")
