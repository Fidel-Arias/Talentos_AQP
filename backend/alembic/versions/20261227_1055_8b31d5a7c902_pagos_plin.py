"""Permitir Plin y códigos alfanuméricos en pagos manuales.

Revision ID: 8b31d5a7c902
Revises: 6f39bc21a75e
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "8b31d5a7c902"
down_revision: str | None = "6f39bc21a75e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_index("ux_pagos_operacion", table_name="pagos")
    op.create_index(
        "ux_pagos_operacion",
        "pagos",
        ["medio", "numero_operacion"],
        unique=True,
        postgresql_where=sa.text(
            "medio IN ('yape_directo', 'transferencia', 'efectivo', 'plin')"
        ),
    )
    op.drop_constraint(op.f("ck_pagos_medio"), "pagos", type_="check")
    op.create_check_constraint(
        op.f("ck_pagos_medio"),
        "pagos",
        "medio IN ('yape_pasarela', 'tarjeta_pasarela', 'yape_directo', 'efectivo', "
        "'transferencia', 'plin')",
    )
    op.drop_constraint(op.f("ck_pagos_manual"), "pagos", type_="check")
    op.create_check_constraint(
        op.f("ck_pagos_manual"),
        "pagos",
        "NOT (medio IN ('yape_directo', 'transferencia', 'efectivo', 'plin')) OR "
        "(fecha_operacion IS NOT NULL AND registrado_por IS NOT NULL AND "
        "(medio IN ('efectivo') OR numero_operacion IS NOT NULL))",
    )
    op.drop_constraint(op.f("ck_pagos_numero_operacion"), "pagos", type_="check")
    op.create_check_constraint(
        op.f("ck_pagos_numero_operacion"),
        "pagos",
        "numero_operacion ~ '^[A-Za-z0-9]{6,20}$'",
    )
    op.drop_constraint(op.f("ck_pagos_pasarela"), "pagos", type_="check")
    op.create_check_constraint(
        op.f("ck_pagos_pasarela"),
        "pagos",
        "medio IN ('yape_directo', 'transferencia', 'efectivo', 'plin') OR "
        "estado IN ('pendiente', 'rechazado') OR mp_payment_id IS NOT NULL",
    )


def downgrade() -> None:
    op.drop_index("ux_pagos_operacion", table_name="pagos")
    op.create_index(
        "ux_pagos_operacion",
        "pagos",
        ["medio", "numero_operacion"],
        unique=True,
        postgresql_where=sa.text("medio IN ('yape_directo', 'transferencia', 'efectivo')"),
    )
    op.drop_constraint(op.f("ck_pagos_pasarela"), "pagos", type_="check")
    op.create_check_constraint(
        op.f("ck_pagos_pasarela"),
        "pagos",
        "medio IN ('yape_directo', 'transferencia', 'efectivo') OR "
        "estado IN ('pendiente', 'rechazado') OR mp_payment_id IS NOT NULL",
    )
    op.drop_constraint(op.f("ck_pagos_numero_operacion"), "pagos", type_="check")
    op.create_check_constraint(
        op.f("ck_pagos_numero_operacion"),
        "pagos",
        "numero_operacion ~ '^[0-9]{6,20}$'",
    )
    op.drop_constraint(op.f("ck_pagos_manual"), "pagos", type_="check")
    op.create_check_constraint(
        op.f("ck_pagos_manual"),
        "pagos",
        "NOT (medio IN ('yape_directo', 'transferencia', 'efectivo')) OR "
        "(fecha_operacion IS NOT NULL AND registrado_por IS NOT NULL AND "
        "(medio = 'efectivo' OR numero_operacion IS NOT NULL))",
    )
    op.drop_constraint(op.f("ck_pagos_medio"), "pagos", type_="check")
    op.create_check_constraint(
        op.f("ck_pagos_medio"),
        "pagos",
        "medio IN ('yape_pasarela', 'tarjeta_pasarela', 'yape_directo', 'efectivo', "
        "'transferencia')",
    )
