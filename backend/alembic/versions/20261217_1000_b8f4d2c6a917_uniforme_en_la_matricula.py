"""inscripciones: compra del uniforme con la matrícula

Pedido del cliente del 17-dic-2026: antes de pagar se pregunta si el alumno ya tiene
uniforme; si no, se suma su precio (S/ 90) al primer pago.

- El uniforme es una tarifa más: su precio se edita en el panel.
- inscripciones.monto_uniforme_centimos guarda el precio al inscribirse (0 = no lo compró,
  como todas las inscripciones anteriores).

Revision ID: b8f4d2c6a917
Revises: a3d9e5b17c48
Create Date: 2026-12-17 10:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "b8f4d2c6a917"
down_revision: str | None = "a3d9e5b17c48"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CHECK = "ck_tarifas_concepto"
ANTERIORES = "'matricula', 'mensual', 'semestral', 'anual'"


def upgrade() -> None:
    op.drop_constraint(op.f(CHECK), "tarifas", type_="check")
    op.create_check_constraint(op.f(CHECK), "tarifas", f"concepto IN ({ANTERIORES}, 'uniforme')")
    op.execute(
        "INSERT INTO tarifas (concepto, monto_centimos, vigente_desde)"
        " VALUES ('uniforme', 9000, DATE '2026-12-17')"
    )
    op.add_column(
        "inscripciones",
        sa.Column(
            "monto_uniforme_centimos", sa.Integer(), server_default=sa.text("0"), nullable=False
        ),
    )
    op.create_check_constraint(
        op.f("ck_inscripciones_monto_uniforme"), "inscripciones", "monto_uniforme_centimos >= 0"
    )


def downgrade() -> None:
    # Se pierde qué familias compraron uniforme: respaldar antes si ya hay ventas.
    op.drop_column("inscripciones", "monto_uniforme_centimos")
    op.execute("DELETE FROM tarifas WHERE concepto = 'uniforme'")
    op.drop_constraint(op.f(CHECK), "tarifas", type_="check")
    op.create_check_constraint(op.f(CHECK), "tarifas", f"concepto IN ({ANTERIORES})")
