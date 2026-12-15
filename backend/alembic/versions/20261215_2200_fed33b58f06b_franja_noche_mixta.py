"""inscripciones: la noche admite varones de toda edad y damas desde 18 (VG-38)

Respuesta del cliente (15-dic-2026): en la franja de la noche (Don Bosco, 18:00-19:30),
con el mismo cupo, entran los varones de cualquier edad y las mujeres solo si tienen 18 o
más. No es una categoría nueva: se cambia la de "Varones 18+".

- categorias.edad_min_femenino (nullable): en una categoría mixta, la edad mínima de las
  mujeres. NULL = la misma edad_min para todos.
- "Varones 18+" pasa a "Varones y damas mayores": mixta, desde la menor edad mínima de las
  demás categorías hasta 99, y damas desde 18.

Si la categoría ya no se llama "Varones 18+" (renombrada desde el panel), solo se agrega
la columna: el propietario la ajusta desde el panel.

Revision ID: fed33b58f06b
Revises: d5f2a7c9e831
Create Date: 2026-12-15 22:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "fed33b58f06b"
down_revision: str | None = "d5f2a7c9e831"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ANTES = "Varones 18+"
DESPUES = "Varones y damas mayores"
EDAD_MIN_DAMAS = 18
RESTRICCION = "ck_categorias_edad_min_femenino"


def upgrade() -> None:
    op.add_column("categorias", sa.Column("edad_min_femenino", sa.SmallInteger(), nullable=True))
    op.execute(
        f"ALTER TABLE categorias ADD CONSTRAINT {RESTRICCION}"
        " CHECK (edad_min_femenino IS NULL OR edad_min_femenino >= edad_min)"
    )
    # Sin otras categorías, conserva su edad mínima (COALESCE). Si ya existe una con el
    # nombre nuevo, no la toca (el nombre es único).
    op.execute(
        f"""
        UPDATE categorias
        SET nombre = '{DESPUES}',
            sexo = NULL,
            edad_min = COALESCE(
                (SELECT min(otra.edad_min) FROM categorias otra WHERE otra.nombre <> '{ANTES}'),
                categorias.edad_min
            ),
            edad_max = 99,
            edad_min_femenino = {EDAD_MIN_DAMAS}
        WHERE nombre = '{ANTES}'
          AND NOT EXISTS (SELECT 1 FROM categorias ya WHERE ya.nombre = '{DESPUES}')
        """
    )


def downgrade() -> None:
    op.execute(
        f"""
        UPDATE categorias
        SET nombre = '{ANTES}', sexo = 'M', edad_min = 18, edad_max = 99
        WHERE nombre = '{DESPUES}'
          AND NOT EXISTS (SELECT 1 FROM categorias ya WHERE ya.nombre = '{ANTES}')
        """
    )
    op.execute(f"ALTER TABLE categorias DROP CONSTRAINT {RESTRICCION}")
    op.drop_column("categorias", "edad_min_femenino")
