"""Permitir registros administrativos incompletos.

Revision ID: 9e7b1f2c4a10
Revises: 6f39bc21a75e
"""

from collections.abc import Sequence

from sqlalchemy import BigInteger
from sqlalchemy.dialects.postgresql import CHAR

from alembic import op

revision: str = "9e7b1f2c4a10"
down_revision: str | None = "d4e8a1b6c530"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint("datos_personales", "alumnos", type_="check")
    op.alter_column("alumnos", "sexo", existing_type=CHAR(1), nullable=True)
    op.alter_column("inscripciones", "consentimiento_id", existing_type=BigInteger(), nullable=True)


def downgrade() -> None:
    op.execute("DELETE FROM inscripciones WHERE consentimiento_id IS NULL")
    op.execute("UPDATE alumnos SET sexo = 'M' WHERE sexo IS NULL")
    op.execute(
        "UPDATE alumnos SET nombres = '', apellidos = '', dni = '' "
        "WHERE nombres IS NULL OR apellidos IS NULL OR dni IS NULL"
    )
    op.alter_column("alumnos", "sexo", existing_type=CHAR(1), nullable=False)
    op.create_check_constraint(
        "datos_personales",
        "alumnos",
        "anonimizado_en IS NOT NULL OR (nombres IS NOT NULL AND apellidos IS NOT NULL "
        "AND dni IS NOT NULL AND fecha_nacimiento IS NOT NULL)",
    )
    op.alter_column(
        "inscripciones", "consentimiento_id", existing_type=BigInteger(), nullable=False
    )
