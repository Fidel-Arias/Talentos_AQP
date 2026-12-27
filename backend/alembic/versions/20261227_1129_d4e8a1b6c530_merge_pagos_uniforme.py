"""Unir pagos manuales/Plin con uniforme y talla del uniforme.

Revision ID: d4e8a1b6c530
Revises: c5e1a7d39b04, 8b31d5a7c902
"""

from collections.abc import Sequence

revision: str = "d4e8a1b6c530"
down_revision: tuple[str, str] | None = ("c5e1a7d39b04", "8b31d5a7c902")
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
