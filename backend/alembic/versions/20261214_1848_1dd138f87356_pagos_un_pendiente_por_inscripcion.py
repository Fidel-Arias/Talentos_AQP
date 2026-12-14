"""pagos: como máximo un pago pendiente por inscripción (VG-5)

Agrega ``ux_pagos_pendiente`` del diseño de datos v0.2, §4.2, que faltó en la
migración b44b9e983ba4: un doble clic en "Pagar" no debe crear dos pagos.

Si ya existieran pendientes duplicados, la migración falla: hay que resolverlos a
mano antes (en desarrollo, borrar los sobrantes).

Revision ID: 1dd138f87356
Revises: a4af3e440cd1
Create Date: 2026-12-14 18:48:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "1dd138f87356"
down_revision: str | None = "a4af3e440cd1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(
        "ux_pagos_pendiente",
        "pagos",
        ["inscripcion_id"],
        unique=True,
        postgresql_where=sa.text("estado = 'pendiente'"),
    )


def downgrade() -> None:
    op.drop_index(
        "ux_pagos_pendiente", table_name="pagos", postgresql_where=sa.text("estado = 'pendiente'")
    )
