"""Base declarativa de SQLAlchemy.

Convenciones (docs/inscripciones/03-diseno-datos.md):
- Tablas en plural y snake_case.
- PK ``id BIGINT GENERATED ALWAYS AS IDENTITY``.
- Fechas ``TIMESTAMPTZ`` en UTC; montos en céntimos (INTEGER).
- Estados como VARCHAR + CHECK.

Cada módulo define sus modelos en ``app/modules/<modulo>/models.py`` y los
importa en ``app/db/models.py`` para que Alembic los detecte.
"""

from sqlalchemy import BigInteger, Identity, MetaData
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Nombres de constraints deterministas: Alembic genera migraciones estables.
NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class IdMixin:
    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
