"""inscripciones: la reserva de cupo dura 48 horas

Decisión del 15-dic-2026: con el pago solo por Yape (C-17) la academia registra el pago a
mano, y el aviso a las familias y el sistema deben decir lo mismo.

- El máximo de periodos.minutos_reserva pasa de 1440 (24 h) a 2880 (48 h), y el valor por
  defecto, de 30 a 2880.
- Los periodos que ya existen pasan a 48 horas. Solo vale para las reservas nuevas: las que
  ya están hechas conservan su reserva_expira_en.

Revision ID: a3d9e5b17c48
Revises: fed33b58f06b
Create Date: 2026-12-16 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "a3d9e5b17c48"
down_revision: str | None = "fed33b58f06b"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CHECK = "ck_periodos_minutos_reserva"


def upgrade() -> None:
    op.drop_constraint(op.f(CHECK), "periodos", type_="check")
    op.create_check_constraint(op.f(CHECK), "periodos", "minutos_reserva BETWEEN 10 AND 2880")
    op.alter_column("periodos", "minutos_reserva", server_default=sa.text("2880"))
    op.execute("UPDATE periodos SET minutos_reserva = 2880")


def downgrade() -> None:
    op.execute("UPDATE periodos SET minutos_reserva = 1440 WHERE minutos_reserva > 1440")
    op.alter_column("periodos", "minutos_reserva", server_default=sa.text("30"))
    op.drop_constraint(op.f(CHECK), "periodos", type_="check")
    op.create_check_constraint(op.f(CHECK), "periodos", "minutos_reserva BETWEEN 10 AND 1440")
