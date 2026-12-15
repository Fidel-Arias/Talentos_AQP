"""pagos: capturas del Yape subidas por el apoderado (cambio C-17)

La academia deja Mercado Pago por la comisión. El pago por Yape no cambia, pero la captura
que antes se enviaba por WhatsApp ahora se sube a la plataforma y queda en su inscripción.

Revision ID: e7b1c4d9a2f6
Revises: d5f2a7c9e831
Create Date: 2026-12-15 22:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "e7b1c4d9a2f6"
down_revision: str | None = "d5f2a7c9e831"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "capturas_pago",
        sa.Column("inscripcion_id", sa.BigInteger(), nullable=False),
        sa.Column("subida_por", sa.BigInteger(), nullable=False),
        sa.Column("contenido", sa.LargeBinary(), nullable=False),
        sa.Column("tipo_mime", sa.String(length=20), nullable=False),
        sa.Column("tamano_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.CHAR(length=64), nullable=False),
        sa.Column(
            "subida_en",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.CheckConstraint(
            "tipo_mime IN ('image/jpeg', 'image/png', 'image/webp')",
            name=op.f("ck_capturas_pago_tipo_mime"),
        ),
        sa.CheckConstraint(
            "tamano_bytes > 0 AND tamano_bytes <= 5242880", name=op.f("ck_capturas_pago_tamano")
        ),
        sa.ForeignKeyConstraint(
            ["inscripcion_id"],
            ["inscripciones.id"],
            name=op.f("fk_capturas_pago_inscripcion_id_inscripciones"),
        ),
        sa.ForeignKeyConstraint(
            ["subida_por"], ["usuarios.id"], name=op.f("fk_capturas_pago_subida_por_usuarios")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_capturas_pago")),
    )
    op.create_index(
        op.f("ix_capturas_pago_inscripcion_id"), "capturas_pago", ["inscripcion_id"]
    )
    op.create_index(op.f("ix_capturas_pago_sha256"), "capturas_pago", ["sha256"])


def downgrade() -> None:
    op.drop_index(op.f("ix_capturas_pago_sha256"), table_name="capturas_pago")
    op.drop_index(op.f("ix_capturas_pago_inscripcion_id"), table_name="capturas_pago")
    op.drop_table("capturas_pago")
