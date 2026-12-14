"""Registro de modelos para Alembic.

Importa aquí los modelos de cada módulo para que ``alembic revision --autogenerate``
los detecte. Ejemplo (VG-5):

    from app.modules.inscripciones import models as _inscripciones  # noqa: F401
"""

from app.db.base import Base
from app.modules.auth import models as _auth  # noqa: F401

__all__ = ["Base"]
