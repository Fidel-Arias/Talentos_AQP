"""Quita el estado pendiente_examen: el pago aprobado matricula directo.

El examen de rendimiento quedó fuera del alcance (decisión del cliente). Las
inscripciones que quedaron en ``pendiente_examen`` ya pagaron, así que pasan a
``matriculada``; sus CHECK de estado y de carnet se actualizan junto con el
índice parcial único de cupo.

Revision ID: a7f2c3d9e1b4
Revises: d4e8a1b6c530
Create Date: 2026-12-29 11:30:00

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a7f2c3d9e1b4"
down_revision: str | None = "d4e8a1b6c530"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None

_CHECK_ESTADO = op.f("ck_inscripciones_estado")
_CHECK_CARNET = op.f("ck_inscripciones_carnet")
_INDICE = "ux_inscripcion_activa"


def upgrade() -> None:
    op.execute("UPDATE inscripciones SET estado = 'matriculada' WHERE estado = 'pendiente_examen'")
    op.drop_index(_INDICE, table_name="inscripciones")
    op.create_index(
        _INDICE,
        "inscripciones",
        ["alumno_id", "periodo_id"],
        unique=True,
        postgresql_where=sa.text(
            "estado IN ('pendiente_pago', 'matriculada', 'en_revision')"
        ),
    )
    op.drop_constraint(_CHECK_ESTADO, "inscripciones", type_="check")
    op.create_check_constraint(
        _CHECK_ESTADO,
        "inscripciones",
        "estado IN ('pendiente_pago', 'matriculada', 'vencida', 'en_revision', 'anulada')",
    )
    op.drop_constraint(_CHECK_CARNET, "inscripciones", type_="check")
    op.create_check_constraint(
        _CHECK_CARNET,
        "inscripciones",
        "estado NOT IN ('matriculada', 'en_revision') OR codigo_carnet IS NOT NULL",
    )


def downgrade() -> None:
    # No se puede volver a pendiente_examen sin saber qué matriculadas ya rendían
    # examen; se restaura solo el esquema.
    op.drop_constraint(_CHECK_CARNET, "inscripciones", type_="check")
    op.create_check_constraint(
        _CHECK_CARNET,
        "inscripciones",
        "estado NOT IN ('pendiente_examen', 'matriculada', 'en_revision')"
        " OR codigo_carnet IS NOT NULL",
    )
    op.drop_constraint(_CHECK_ESTADO, "inscripciones", type_="check")
    op.create_check_constraint(
        _CHECK_ESTADO,
        "inscripciones",
        "estado IN ('pendiente_pago', 'pendiente_examen', 'matriculada', 'vencida',"
        " 'en_revision', 'anulada')",
    )
    op.drop_index(_INDICE, table_name="inscripciones")
    op.create_index(
        _INDICE,
        "inscripciones",
        ["alumno_id", "periodo_id"],
        unique=True,
        postgresql_where=sa.text(
            "estado IN ('pendiente_pago', 'pendiente_examen', 'matriculada', 'en_revision')"
        ),
    )
