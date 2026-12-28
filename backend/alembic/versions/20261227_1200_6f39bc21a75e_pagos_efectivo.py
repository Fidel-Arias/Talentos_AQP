"""Aceptar efectivo como pago manual de una inscripción.

Revision ID: 6f39bc21a75e
Revises: fed33b58f06b
Create Date: 2026-12-27 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "6f39bc21a75e"
down_revision: str | None = "fed33b58f06b"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint(op.f("ck_pagos_manual"), "pagos", type_="check")
    op.create_check_constraint(
        op.f("ck_pagos_manual"),
        "pagos",
        "NOT (medio IN ('yape_directo', 'transferencia', 'efectivo')) OR "
        "(fecha_operacion IS NOT NULL AND registrado_por IS NOT NULL AND "
        "(medio = 'efectivo' OR numero_operacion IS NOT NULL))",
    )
    op.drop_constraint(op.f("ck_pagos_pasarela"), "pagos", type_="check")
    op.create_check_constraint(
        op.f("ck_pagos_pasarela"),
        "pagos",
        "medio IN ('yape_directo', 'transferencia', 'efectivo') OR "
        "estado IN ('pendiente', 'rechazado') OR mp_payment_id IS NOT NULL",
    )
    op.drop_constraint(op.f("ck_pagos_medio"), "pagos", type_="check")
    op.create_check_constraint(
        op.f("ck_pagos_medio"),
        "pagos",
        "medio IN ('yape_pasarela', 'tarjeta_pasarela', 'yape_directo', 'efectivo', "
        "'transferencia')",
    )
    op.drop_index("ux_pagos_operacion", table_name="pagos")
    op.create_index(
        "ux_pagos_operacion",
        "pagos",
        ["medio", "numero_operacion"],
        unique=True,
        postgresql_where=sa.text("medio IN ('yape_directo', 'transferencia', 'efectivo')"),
    )


def downgrade() -> None:
    op.drop_index("ux_pagos_operacion", table_name="pagos")
    op.create_index(
        "ux_pagos_operacion",
        "pagos",
        ["medio", "numero_operacion"],
        unique=True,
        postgresql_where=sa.text("medio IN ('yape_directo', 'transferencia')"),
    )
    op.drop_constraint(op.f("ck_pagos_medio"), "pagos", type_="check")
    op.create_check_constraint(
        op.f("ck_pagos_medio"),
        "pagos",
        "medio IN ('yape_pasarela', 'tarjeta_pasarela', 'yape_directo', 'transferencia')",
    )
    op.drop_constraint(op.f("ck_pagos_pasarela"), "pagos", type_="check")
    op.create_check_constraint(
        op.f("ck_pagos_pasarela"),
        "pagos",
        "medio IN ('yape_directo', 'transferencia') OR "
        "estado IN ('pendiente', 'rechazado') OR mp_payment_id IS NOT NULL",
    )
    op.drop_constraint(op.f("ck_pagos_manual"), "pagos", type_="check")
    op.create_check_constraint(
        op.f("ck_pagos_manual"),
        "pagos",
        "NOT (medio IN ('yape_directo', 'transferencia')) OR "
        "(numero_operacion IS NOT NULL AND fecha_operacion IS NOT NULL AND "
        "registrado_por IS NOT NULL)",
    )
