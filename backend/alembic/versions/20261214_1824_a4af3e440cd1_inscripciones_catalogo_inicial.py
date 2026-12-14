"""inscripciones: catálogo inicial (VG-5)

Datos estables de docs/inscripciones/03-diseno-datos.md v0.2, §8.1, y las tarifas
que pide Jira VG-5 (matrícula S/ 30 y mensualidad S/ 170).

- Usa SQL directo, sin importar los modelos ORM: así no se rompe cuando cambien.
- Las FK se resuelven por nombre con subconsultas.
- PROVISIONAL hasta que el cliente confirme franjas y horarios (Jira VG-12). Los
  cambios posteriores se hacen con una migración nueva o desde el panel, nunca
  editando esta.
- Verificación: 3 franjas x 2 sedes x 2 horarios x 2 canchas x 15 = 360 cupos de mañana.

Revision ID: a4af3e440cd1
Revises: b44b9e983ba4
Create Date: 2026-12-14 18:24:31.000000
"""

from collections.abc import Sequence

from alembic import op

revision: str = "a4af3e440cd1"
down_revision: str | None = "b44b9e983ba4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SEDES = ("Don Bosco", "Cayma")
# Don Bosco tiene 4 canchas (la tarde usa las 4); Cayma, 2 (E-01.7 a E-01.9).
CANCHAS = {"Don Bosco": 4, "Cayma": 2}
CATEGORIAS = (
    # nombre, edad_min, edad_max, sexo (NULL = mixta). En 13–17 solo hay señoritas.
    ("Señoritas 13–17", 13, 17, "'F'"),
    ("Niños 5–9", 5, 9, "NULL"),
    ("Niños 10–12", 10, 12, "NULL"),
)
GRUPOS_DIAS = (
    # codigo, nombre, días ISO (1 = lunes)
    ("LMV", "Lunes, miércoles y viernes", (1, 3, 5)),
    ("MJS", "Martes, jueves y sábado", (2, 4, 6)),
)
NIVELES = (
    # nombre, orden, grupo de días (E-01.1, E-01.2)
    ("Básico", 1, "MJS"),
    ("Intermedio", 2, "MJS"),
    ("Avanzado", 3, "LMV"),
)
FRANJAS_MANANA = (
    # categoría, hora_inicio, hora_fin (E-01.4 a E-01.6)
    ("Señoritas 13–17", "08:00", "09:30"),
    ("Niños 5–9", "09:30", "11:00"),
    ("Niños 10–12", "11:00", "11:30"),
)
# Canchas que usa cada horario de la mañana (E-01.8).
CANCHAS_MANANA = ("Cancha 1", "Cancha 2")
TARIFAS = (
    # concepto, céntimos. Semestral y anual: pendientes del cliente (P-05).
    ("matricula", 3000),
    ("mensual", 17000),
)
VIGENTE_DESDE = "2026-12-14"


def upgrade() -> None:
    for sede in SEDES:
        op.execute(f"INSERT INTO sedes (nombre) VALUES ('{sede}')")
        for n in range(1, CANCHAS[sede] + 1):
            op.execute(
                "INSERT INTO canchas (sede_id, nombre)"
                f" SELECT id, 'Cancha {n}' FROM sedes WHERE nombre = '{sede}'"
            )

    for nombre, edad_min, edad_max, sexo in CATEGORIAS:
        op.execute(
            "INSERT INTO categorias (nombre, edad_min, edad_max, sexo)"
            f" VALUES ('{nombre}', {edad_min}, {edad_max}, {sexo})"
        )

    for codigo, nombre, dias in GRUPOS_DIAS:
        op.execute(f"INSERT INTO grupos_dias (codigo, nombre) VALUES ('{codigo}', '{nombre}')")
        for dia in dias:
            op.execute(
                "INSERT INTO grupos_dias_detalle (grupo_dias_id, dia_semana)"
                f" SELECT id, {dia} FROM grupos_dias WHERE codigo = '{codigo}'"
            )

    for nombre, orden, grupo in NIVELES:
        op.execute(
            "INSERT INTO niveles (nombre, orden, grupo_dias_id)"
            f" SELECT '{nombre}', {orden}, id FROM grupos_dias WHERE codigo = '{grupo}'"
        )

    for sede in SEDES:
        for categoria, inicio, fin in FRANJAS_MANANA:
            op.execute(
                "INSERT INTO franjas (sede_id, categoria_id, hora_inicio, hora_fin)"
                f" SELECT s.id, c.id, '{inicio}', '{fin}' FROM sedes s, categorias c"
                f" WHERE s.nombre = '{sede}' AND c.nombre = '{categoria}'"
            )

    # Cada franja de la mañana x {LMV, MJS}, con las canchas 1 y 2 de su sede.
    op.execute(
        "INSERT INTO horarios (franja_id, grupo_dias_id)"
        " SELECT f.id, g.id FROM franjas f CROSS JOIN grupos_dias g"
    )
    nombres_canchas = ", ".join(f"'{c}'" for c in CANCHAS_MANANA)
    op.execute(
        "INSERT INTO horarios_canchas (horario_id, cancha_id)"
        " SELECT h.id, c.id FROM horarios h"
        " JOIN franjas f ON f.id = h.franja_id"
        f" JOIN canchas c ON c.sede_id = f.sede_id AND c.nombre IN ({nombres_canchas})"
    )

    for concepto, centimos in TARIFAS:
        op.execute(
            "INSERT INTO tarifas (concepto, monto_centimos, vigente_desde)"
            f" VALUES ('{concepto}', {centimos}, '{VIGENTE_DESDE}')"
        )


def downgrade() -> None:
    # Solo se puede revertir si aún no hay inscripciones que usen el catálogo.
    conceptos = ", ".join(f"'{c}'" for c, _ in TARIFAS)
    op.execute(
        f"DELETE FROM tarifas WHERE concepto IN ({conceptos})"
        f" AND vigente_desde = '{VIGENTE_DESDE}'"
    )
    op.execute("DELETE FROM horarios_canchas")
    op.execute("DELETE FROM horarios")
    op.execute("DELETE FROM franjas")
    op.execute("DELETE FROM niveles")
    op.execute("DELETE FROM grupos_dias_detalle")
    op.execute("DELETE FROM grupos_dias")
    op.execute("DELETE FROM categorias")
    op.execute("DELETE FROM canchas")
    op.execute("DELETE FROM sedes")
