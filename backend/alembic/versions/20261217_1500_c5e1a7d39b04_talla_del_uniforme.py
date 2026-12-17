"""inscripciones: talla del uniforme comprado con la matrícula

Pedido de la academia del 17-dic-2026. NULL = no compró uniforme (o lo compró antes de que
se preguntara la talla).

Revision ID: c5e1a7d39b04
Revises: b8f4d2c6a917
Create Date: 2026-12-17 15:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "c5e1a7d39b04"
down_revision: str | None = "b8f4d2c6a917"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("inscripciones", sa.Column("talla_uniforme", sa.String(2), nullable=True))
    op.create_check_constraint(
        op.f("ck_inscripciones_talla_uniforme"),
        "inscripciones",
        "talla_uniforme IN ('12', '14', '16', 'S', 'M', 'L', 'XL')",
    )


def downgrade() -> None:
    # Se pierden las tallas pedidas: respaldar antes si ya hay ventas.
    op.drop_column("inscripciones", "talla_uniforme")
