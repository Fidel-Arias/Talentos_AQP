"""tarifas: matrícula S/ 35 y mensualidad S/ 175 desde el 15-dic-2026

Precios confirmados por el cliente. Se hace como el panel de admin (``fijar_tarifa``):
la tarifa vigente se cierra el día anterior y se agrega la nueva, así queda el
historial y las inscripciones ya reservadas conservan la foto del precio anterior.

- Si el panel ya puso un precio con inicio el 15-dic-2026, solo se corrige el monto.
- Si hay un precio programado para más adelante, la tarifa nueva termina el día
  anterior a ese, para no superponerse (ex_tarifas_vigencia).

Revision ID: 5c2e7a9d1f40
Revises: 1dd138f87356
Create Date: 2026-12-15 11:30:00.000000
"""

from collections.abc import Sequence

from alembic import op

revision: str = "5c2e7a9d1f40"
down_revision: str | None = "1dd138f87356"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DESDE = "2026-12-15"
HASTA_ANTERIOR = "2026-12-14"
TARIFAS = (
    # concepto, céntimos
    ("matricula", 3500),
    ("mensual", 17500),
)


def upgrade() -> None:
    for concepto, centimos in TARIFAS:
        # 1. La tarifa que cubre el 15-dic y empezó antes termina el 14-dic.
        op.execute(
            f"UPDATE tarifas SET vigente_hasta = DATE '{HASTA_ANTERIOR}'"
            f" WHERE concepto = '{concepto}' AND vigente_desde < DATE '{DESDE}'"
            f" AND (vigente_hasta IS NULL OR vigente_hasta >= DATE '{DESDE}')"
        )
        # 2. Si ya hay una que empieza el 15-dic, solo se corrige el monto.
        op.execute(
            f"UPDATE tarifas SET monto_centimos = {centimos}"
            f" WHERE concepto = '{concepto}' AND vigente_desde = DATE '{DESDE}'"
        )
        # 3. Si no, se agrega, hasta el día antes del próximo precio programado (si hay).
        op.execute(
            "INSERT INTO tarifas (concepto, monto_centimos, vigente_desde, vigente_hasta)"
            f" SELECT '{concepto}', {centimos}, DATE '{DESDE}',"
            f" (SELECT MIN(vigente_desde) - 1 FROM tarifas"
            f"  WHERE concepto = '{concepto}' AND vigente_desde > DATE '{DESDE}')"
            f" WHERE NOT EXISTS (SELECT 1 FROM tarifas"
            f"  WHERE concepto = '{concepto}' AND vigente_desde = DATE '{DESDE}')"
        )


def downgrade() -> None:
    for concepto, centimos in TARIFAS:
        op.execute(
            f"DELETE FROM tarifas WHERE concepto = '{concepto}'"
            f" AND vigente_desde = DATE '{DESDE}' AND monto_centimos = {centimos}"
        )
        # Reabre la anterior solo si no queda ninguna otra abierta del concepto.
        op.execute(
            f"UPDATE tarifas SET vigente_hasta = NULL"
            f" WHERE concepto = '{concepto}' AND vigente_hasta = DATE '{HASTA_ANTERIOR}'"
            f" AND NOT EXISTS (SELECT 1 FROM tarifas t2"
            f"  WHERE t2.concepto = '{concepto}' AND t2.vigente_hasta IS NULL)"
        )
