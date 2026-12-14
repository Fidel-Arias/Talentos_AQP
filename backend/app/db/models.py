"""Registro de modelos para Alembic.

Importa aquí los modelos de cada módulo para que ``alembic revision --autogenerate``
los detecte. Ejemplo (VG-5):

    from app.modules.inscripciones import models as _inscripciones  # noqa: F401
"""

from app.db.base import Base

__all__ = ["Base"]
