"""inscripciones: horarios oficiales de los afiches de la academia (15-dic-2026)

Afiches "Horarios sede Cayma" y "Horarios sede Don Bosco" (inicio 4 de enero):
- L-M-V: Avanzado; M-J-S: Básico e Intermedio (ya era así).
- Mañana, en las dos sedes: 08:00-09:30 (13+), 09:30-11:00 (06-09), 11:00-12:30 (10-12).
- Tarde, solo Don Bosco: 13:30-15:00 (06-11), 15:00-16:30 (12-14), 16:30-18:00 (15-17).
- Noche, solo Don Bosco: 18:00-19:30 (18+, varones).

Respuestas del cliente: las franjas de 12-14 y 15-17 son de señoritas, como la de 13+;
la noche es solo de varones mayores de 18. Cada horario tiene 30 cupos (2 canchas de 15).

Cambios:
- La franja de 10 a 12 años termina a las 12:30 (no a las 11:30).
- La categoría de 5 a 9 años pasa a ser de 6 a 9 años.
- Todos los horarios quedan con 2 canchas (30 cupos); la tarde tenía 4 (60).
- Franjas nuevas en Don Bosco: Señoritas 12–14, Señoritas 15–17 y Varones 18+.
- Direcciones de las sedes.

Revision ID: 9e4c2b7a5d13
Revises: 7b3d1e9a2c64
Create Date: 2026-12-15 19:00:00.000000
"""

from collections.abc import Sequence

from alembic import op

revision: str = "9e4c2b7a5d13"
down_revision: str | None = "7b3d1e9a2c64"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DON_BOSCO = "Don Bosco"
# (categoría, edad_min, edad_max, sexo, inicio, fin)
NUEVAS = [
    ("Señoritas 12–14", 12, 14, "F", "15:00", "16:30"),
    ("Señoritas 15–17", 15, 17, "F", "16:30", "18:00"),
    ("Varones 18+", 18, 99, "M", "18:00", "19:30"),
]
DIRECCIONES = {
    "Don Bosco": "Don Bosco 405, Cercado",
    "Cayma": "Calle Los Arces 400, Colegio Rey de Reyes",
}
CANCHAS_POR_HORARIO = 2  # 2 × 15 = 30 cupos


def _fin_10_12(desde: str, hasta: str) -> None:
    op.execute(
        f"UPDATE franjas SET hora_fin = '{hasta}'"
        " FROM categorias c WHERE c.id = franjas.categoria_id"
        " AND c.nombre = 'Niños 10–12' AND franjas.hora_inicio = '11:00'"
        f" AND franjas.hora_fin = '{desde}'"
    )


def upgrade() -> None:
    _fin_10_12("11:30", "12:30")
    op.execute(
        "UPDATE categorias SET nombre = 'Niños 6–9', edad_min = 6 WHERE nombre = 'Niños 5–9'"
    )
    # 30 cupos por horario: se quedan las 2 primeras canchas de cada uno.
    op.execute(
        "DELETE FROM horarios_canchas hc USING ("
        "  SELECT horario_id, cancha_id,"
        "         row_number() OVER (PARTITION BY horario_id ORDER BY cancha_id) AS n"
        "  FROM horarios_canchas) r"
        " WHERE hc.horario_id = r.horario_id AND hc.cancha_id = r.cancha_id"
        f" AND r.n > {CANCHAS_POR_HORARIO}"
    )
    for nombre, edad_min, edad_max, sexo, inicio, fin in NUEVAS:
        op.execute(
            "INSERT INTO categorias (nombre, edad_min, edad_max, sexo)"
            f" VALUES ('{nombre}', {edad_min}, {edad_max}, '{sexo}')"
        )
        op.execute(
            "INSERT INTO franjas (sede_id, categoria_id, hora_inicio, hora_fin)"
            f" SELECT s.id, c.id, '{inicio}', '{fin}' FROM sedes s, categorias c"
            f" WHERE s.nombre = '{DON_BOSCO}' AND c.nombre = '{nombre}'"
        )
        op.execute(
            "INSERT INTO horarios (franja_id, grupo_dias_id)"
            " SELECT f.id, g.id FROM franjas f"
            " JOIN categorias c ON c.id = f.categoria_id CROSS JOIN grupos_dias g"
            f" WHERE c.nombre = '{nombre}'"
        )
        op.execute(
            "INSERT INTO horarios_canchas (horario_id, cancha_id)"
            " SELECT h.id, ca.id FROM horarios h"
            " JOIN franjas f ON f.id = h.franja_id"
            " JOIN categorias c ON c.id = f.categoria_id"
            " JOIN canchas ca ON ca.sede_id = f.sede_id"
            f" WHERE c.nombre = '{nombre}' AND ca.id IN ("
            "   SELECT id FROM canchas WHERE sede_id = f.sede_id"
            f"   ORDER BY id LIMIT {CANCHAS_POR_HORARIO})"
        )
    for sede, direccion in DIRECCIONES.items():
        op.execute(f"UPDATE sedes SET direccion = '{direccion}' WHERE nombre = '{sede}'")


def downgrade() -> None:
    # Solo se puede revertir si aún no hay inscripciones en las franjas nuevas.
    op.execute("UPDATE sedes SET direccion = NULL")
    for nombre, *_ in reversed(NUEVAS):
        filtro = f"SELECT id FROM categorias WHERE nombre = '{nombre}'"
        franjas = f"SELECT id FROM franjas WHERE categoria_id IN ({filtro})"
        horarios = f"SELECT id FROM horarios WHERE franja_id IN ({franjas})"
        op.execute(f"DELETE FROM horarios_canchas WHERE horario_id IN ({horarios})")
        op.execute(f"DELETE FROM horarios WHERE franja_id IN ({franjas})")
        op.execute(f"DELETE FROM franjas WHERE categoria_id IN ({filtro})")
        op.execute(f"DELETE FROM categorias WHERE nombre = '{nombre}'")
    # La tarde de 6 a 11 vuelve a usar las 4 canchas de Don Bosco.
    op.execute(
        "INSERT INTO horarios_canchas (horario_id, cancha_id)"
        " SELECT h.id, ca.id FROM horarios h"
        " JOIN franjas f ON f.id = h.franja_id"
        " JOIN categorias c ON c.id = f.categoria_id"
        " JOIN canchas ca ON ca.sede_id = f.sede_id"
        " WHERE c.nombre = 'Niños 6–11'"
        " ON CONFLICT DO NOTHING"
    )
    op.execute(
        "UPDATE categorias SET nombre = 'Niños 5–9', edad_min = 5 WHERE nombre = 'Niños 6–9'"
    )
    _fin_10_12("12:30", "11:30")
