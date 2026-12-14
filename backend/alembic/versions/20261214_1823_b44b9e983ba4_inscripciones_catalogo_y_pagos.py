"""inscripciones: catálogo, inscripciones y pagos (VG-5)

Tablas de la Entrega 1 según docs/inscripciones/03-diseno-datos.md v0.2 (§3.2 a §3.4,
§4.2 y §6). Ajustes de la Entrega 1 (Jira VG-5): ``pagos.medio`` acepta
``transferencia`` y el número de operación es único por medio (``ux_pagos_operacion``).
Quedan para migraciones posteriores: examenes_rendimiento, cambios_sugeridos,
notificaciones y auditoria.

Revision ID: b44b9e983ba4
Revises: c80908b860cf
Create Date: 2026-12-14 18:23:44.958312
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "b44b9e983ba4"
down_revision: str | None = "c80908b860cf"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Para el EXCLUDE de tarifas (extensión de confianza: no requiere superusuario).
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    op.create_table(
        "categorias",
        sa.Column("nombre", sa.String(length=60), nullable=False),
        sa.Column("edad_min", sa.SmallInteger(), nullable=False),
        sa.Column("edad_max", sa.SmallInteger(), nullable=False),
        sa.Column("sexo", sa.CHAR(length=1), nullable=True),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.CheckConstraint("sexo IN ('F', 'M')", name=op.f("ck_categorias_sexo")),
        sa.CheckConstraint("edad_max >= edad_min", name=op.f("ck_categorias_edad_max")),
        sa.CheckConstraint("edad_min >= 3", name=op.f("ck_categorias_edad_min")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_categorias")),
        sa.UniqueConstraint("nombre", name=op.f("uq_categorias_nombre")),
    )
    op.create_table(
        "grupos_dias",
        sa.Column("codigo", sa.String(length=10), nullable=False),
        sa.Column("nombre", sa.String(length=60), nullable=False),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_grupos_dias")),
        sa.UniqueConstraint("codigo", name=op.f("uq_grupos_dias_codigo")),
    )
    op.create_table(
        "periodos",
        sa.Column("nombre", sa.String(length=20), nullable=False),
        sa.Column("fecha_inicio_clases", sa.Date(), nullable=False),
        sa.Column("fecha_fin", sa.Date(), nullable=False),
        sa.Column("fecha_corte_edad", sa.Date(), nullable=False),
        sa.Column(
            "minutos_reserva", sa.SmallInteger(), server_default=sa.text("30"), nullable=False
        ),
        sa.Column(
            "inscripciones_abiertas", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.CheckConstraint("fecha_fin > fecha_inicio_clases", name=op.f("ck_periodos_fechas")),
        sa.CheckConstraint(
            "minutos_reserva BETWEEN 10 AND 1440", name=op.f("ck_periodos_minutos_reserva")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_periodos")),
        sa.UniqueConstraint("nombre", name=op.f("uq_periodos_nombre")),
    )
    op.create_table(
        "sedes",
        sa.Column("nombre", sa.String(length=60), nullable=False),
        sa.Column("direccion", sa.String(length=200), nullable=True),
        sa.Column("activa", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sedes")),
        sa.UniqueConstraint("nombre", name=op.f("uq_sedes_nombre")),
    )
    op.create_table(
        "tarifas",
        sa.Column("concepto", sa.String(length=10), nullable=False),
        sa.Column("monto_centimos", sa.Integer(), nullable=False),
        sa.Column("vigente_desde", sa.Date(), nullable=False),
        sa.Column("vigente_hasta", sa.Date(), nullable=True),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        postgresql.ExcludeConstraint(
            (sa.column("concepto"), "="),
            (sa.text("daterange(vigente_desde, vigente_hasta, '[]')"), "&&"),
            using="gist",
            name="ex_tarifas_vigencia",
        ),
        sa.CheckConstraint(
            "concepto IN ('matricula', 'mensual', 'semestral', 'anual')",
            name=op.f("ck_tarifas_concepto"),
        ),
        sa.CheckConstraint("monto_centimos > 0", name=op.f("ck_tarifas_monto")),
        sa.CheckConstraint("vigente_hasta >= vigente_desde", name=op.f("ck_tarifas_vigencia")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tarifas")),
    )
    op.create_table(
        "webhook_eventos",
        sa.Column(
            "proveedor",
            sa.String(length=20),
            server_default=sa.text("'mercadopago'"),
            nullable=False,
        ),
        sa.Column("evento_id", sa.String(length=60), nullable=False),
        sa.Column("tipo", sa.String(length=40), nullable=False),
        sa.Column("mp_payment_id", sa.String(length=30), nullable=True),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "recibido_en",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("procesado_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_webhook_eventos")),
        sa.UniqueConstraint(
            "proveedor", "evento_id", name=op.f("uq_webhook_eventos_proveedor_evento_id")
        ),
    )
    op.create_index(
        op.f("ix_webhook_eventos_mp_payment_id"), "webhook_eventos", ["mp_payment_id"], unique=False
    )
    op.create_table(
        "alumnos",
        sa.Column("apoderado_id", sa.BigInteger(), nullable=False),
        sa.Column("nombres", sa.String(length=100), nullable=True),
        sa.Column("apellidos", sa.String(length=100), nullable=True),
        sa.Column("dni", sa.CHAR(length=8), nullable=True),
        sa.Column("fecha_nacimiento", sa.Date(), nullable=True),
        sa.Column("sexo", sa.CHAR(length=1), nullable=False),
        sa.Column("anonimizado_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "creado_en", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.CheckConstraint("dni ~ '^[0-9]{8}$'", name=op.f("ck_alumnos_dni")),
        sa.CheckConstraint("sexo IN ('F', 'M')", name=op.f("ck_alumnos_sexo")),
        sa.CheckConstraint(
            "anonimizado_en IS NOT NULL OR (nombres IS NOT NULL AND apellidos IS NOT NULL AND dni IS NOT NULL AND fecha_nacimiento IS NOT NULL)",
            name=op.f("ck_alumnos_datos_personales"),
        ),
        sa.ForeignKeyConstraint(
            ["apoderado_id"], ["usuarios.id"], name=op.f("fk_alumnos_apoderado_id_usuarios")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_alumnos")),
        sa.UniqueConstraint("dni", name=op.f("uq_alumnos_dni")),
    )
    op.create_index(op.f("ix_alumnos_apoderado_id"), "alumnos", ["apoderado_id"], unique=False)
    op.create_table(
        "canchas",
        sa.Column("sede_id", sa.BigInteger(), nullable=False),
        sa.Column("nombre", sa.String(length=30), nullable=False),
        sa.Column("capacidad", sa.SmallInteger(), server_default=sa.text("15"), nullable=False),
        sa.Column("activa", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.CheckConstraint("capacidad > 0", name=op.f("ck_canchas_capacidad")),
        sa.ForeignKeyConstraint(["sede_id"], ["sedes.id"], name=op.f("fk_canchas_sede_id_sedes")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_canchas")),
        sa.UniqueConstraint("sede_id", "nombre", name=op.f("uq_canchas_sede_id_nombre")),
    )
    op.create_table(
        "franjas",
        sa.Column("sede_id", sa.BigInteger(), nullable=False),
        sa.Column("categoria_id", sa.BigInteger(), nullable=False),
        sa.Column("hora_inicio", sa.Time(), nullable=False),
        sa.Column("hora_fin", sa.Time(), nullable=False),
        sa.Column("activa", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.CheckConstraint("hora_fin > hora_inicio", name=op.f("ck_franjas_horas")),
        sa.ForeignKeyConstraint(
            ["categoria_id"], ["categorias.id"], name=op.f("fk_franjas_categoria_id_categorias")
        ),
        sa.ForeignKeyConstraint(["sede_id"], ["sedes.id"], name=op.f("fk_franjas_sede_id_sedes")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_franjas")),
        sa.UniqueConstraint(
            "sede_id",
            "categoria_id",
            "hora_inicio",
            name=op.f("uq_franjas_sede_id_categoria_id_hora_inicio"),
        ),
    )
    op.create_index(
        "ix_franjas_sede_id_activa",
        "franjas",
        ["sede_id"],
        unique=False,
        postgresql_where=sa.text("activa"),
    )
    op.create_table(
        "grupos_dias_detalle",
        sa.Column("grupo_dias_id", sa.BigInteger(), nullable=False),
        sa.Column("dia_semana", sa.SmallInteger(), nullable=False),
        sa.CheckConstraint(
            "dia_semana BETWEEN 1 AND 7", name=op.f("ck_grupos_dias_detalle_dia_semana")
        ),
        sa.ForeignKeyConstraint(
            ["grupo_dias_id"],
            ["grupos_dias.id"],
            name=op.f("fk_grupos_dias_detalle_grupo_dias_id_grupos_dias"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("grupo_dias_id", "dia_semana", name=op.f("pk_grupos_dias_detalle")),
    )
    op.create_table(
        "niveles",
        sa.Column("nombre", sa.String(length=30), nullable=False),
        sa.Column("orden", sa.SmallInteger(), nullable=False),
        sa.Column("grupo_dias_id", sa.BigInteger(), nullable=False),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["grupo_dias_id"], ["grupos_dias.id"], name=op.f("fk_niveles_grupo_dias_id_grupos_dias")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_niveles")),
        sa.UniqueConstraint("nombre", name=op.f("uq_niveles_nombre")),
        sa.UniqueConstraint("orden", name=op.f("uq_niveles_orden")),
    )
    op.create_table(
        "consentimientos",
        sa.Column("apoderado_id", sa.BigInteger(), nullable=False),
        sa.Column("alumno_id", sa.BigInteger(), nullable=False),
        sa.Column("parentesco", sa.String(length=10), nullable=False),
        sa.Column("declara_representacion", sa.Boolean(), nullable=False),
        sa.Column("version", sa.String(length=10), nullable=False),
        sa.Column("texto_sha256", sa.CHAR(length=64), nullable=False),
        sa.Column(
            "aceptado_en",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("revocado_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.CheckConstraint(
            "parentesco IN ('madre', 'padre', 'tutor')", name=op.f("ck_consentimientos_parentesco")
        ),
        sa.CheckConstraint(
            "declara_representacion", name=op.f("ck_consentimientos_declara_representacion")
        ),
        sa.ForeignKeyConstraint(
            ["alumno_id"], ["alumnos.id"], name=op.f("fk_consentimientos_alumno_id_alumnos")
        ),
        sa.ForeignKeyConstraint(
            ["apoderado_id"], ["usuarios.id"], name=op.f("fk_consentimientos_apoderado_id_usuarios")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_consentimientos")),
    )
    op.create_index(
        op.f("ix_consentimientos_alumno_id"), "consentimientos", ["alumno_id"], unique=False
    )
    op.create_table(
        "horarios",
        sa.Column("franja_id", sa.BigInteger(), nullable=False),
        sa.Column("grupo_dias_id", sa.BigInteger(), nullable=False),
        sa.Column("entrenador_id", sa.BigInteger(), nullable=True),
        sa.Column("activo", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["entrenador_id"], ["usuarios.id"], name=op.f("fk_horarios_entrenador_id_usuarios")
        ),
        sa.ForeignKeyConstraint(
            ["franja_id"], ["franjas.id"], name=op.f("fk_horarios_franja_id_franjas")
        ),
        sa.ForeignKeyConstraint(
            ["grupo_dias_id"],
            ["grupos_dias.id"],
            name=op.f("fk_horarios_grupo_dias_id_grupos_dias"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_horarios")),
        sa.UniqueConstraint(
            "franja_id", "grupo_dias_id", name=op.f("uq_horarios_franja_id_grupo_dias_id")
        ),
        sa.UniqueConstraint("id", "franja_id", name=op.f("uq_horarios_id_franja_id")),
    )
    op.create_index(op.f("ix_horarios_entrenador_id"), "horarios", ["entrenador_id"], unique=False)
    op.create_table(
        "horarios_canchas",
        sa.Column("horario_id", sa.BigInteger(), nullable=False),
        sa.Column("cancha_id", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(
            ["cancha_id"], ["canchas.id"], name=op.f("fk_horarios_canchas_cancha_id_canchas")
        ),
        sa.ForeignKeyConstraint(
            ["horario_id"],
            ["horarios.id"],
            name=op.f("fk_horarios_canchas_horario_id_horarios"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("horario_id", "cancha_id", name=op.f("pk_horarios_canchas")),
    )
    op.create_index(
        op.f("ix_horarios_canchas_cancha_id"), "horarios_canchas", ["cancha_id"], unique=False
    )
    op.create_table(
        "inscripciones",
        sa.Column("alumno_id", sa.BigInteger(), nullable=False),
        sa.Column("periodo_id", sa.BigInteger(), nullable=False),
        sa.Column("franja_id", sa.BigInteger(), nullable=False),
        sa.Column("horario_id", sa.BigInteger(), nullable=True),
        sa.Column("nivel_id", sa.BigInteger(), nullable=True),
        sa.Column("es_renovacion", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("consentimiento_id", sa.BigInteger(), nullable=False),
        sa.Column("plan", sa.String(length=10), nullable=False),
        sa.Column("monto_matricula_centimos", sa.Integer(), nullable=False),
        sa.Column("monto_plan_centimos", sa.Integer(), nullable=False),
        sa.Column("fecha_inicio", sa.Date(), nullable=False),
        sa.Column("estado", sa.String(length=20), nullable=False),
        sa.Column("reserva_expira_en", sa.DateTime(timezone=True), nullable=False),
        sa.Column("codigo_carnet", sa.String(length=32), nullable=True),
        sa.Column("motivo_anulacion", sa.String(length=300), nullable=True),
        sa.Column(
            "creado_en", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column(
            "actualizado_en",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.CheckConstraint(
            "estado <> 'anulada' OR btrim(coalesce(motivo_anulacion, '')) <> ''",
            name=op.f("ck_inscripciones_anulada"),
        ),
        sa.CheckConstraint(
            "estado <> 'en_revision' OR nivel_id IS NOT NULL",
            name=op.f("ck_inscripciones_revision"),
        ),
        sa.CheckConstraint(
            "estado <> 'matriculada' OR (horario_id IS NOT NULL AND nivel_id IS NOT NULL)",
            name=op.f("ck_inscripciones_matriculada"),
        ),
        sa.CheckConstraint(
            "estado IN ('pendiente_pago', 'pendiente_examen', 'matriculada', 'vencida', 'en_revision', 'anulada')",
            name=op.f("ck_inscripciones_estado"),
        ),
        sa.CheckConstraint(
            "estado NOT IN ('pendiente_examen', 'matriculada', 'en_revision') OR codigo_carnet IS NOT NULL",
            name=op.f("ck_inscripciones_carnet"),
        ),
        sa.CheckConstraint(
            "plan IN ('mensual', 'semestral', 'anual')", name=op.f("ck_inscripciones_plan")
        ),
        sa.CheckConstraint(
            "NOT es_renovacion OR nivel_id IS NOT NULL", name=op.f("ck_inscripciones_renovacion")
        ),
        sa.CheckConstraint(
            "length(codigo_carnet) = 22", name=op.f("ck_inscripciones_codigo_carnet")
        ),
        sa.CheckConstraint(
            "monto_matricula_centimos >= 0", name=op.f("ck_inscripciones_monto_matricula")
        ),
        sa.CheckConstraint("monto_plan_centimos >= 0", name=op.f("ck_inscripciones_monto_plan")),
        sa.ForeignKeyConstraint(
            ["alumno_id"], ["alumnos.id"], name=op.f("fk_inscripciones_alumno_id_alumnos")
        ),
        sa.ForeignKeyConstraint(
            ["consentimiento_id"],
            ["consentimientos.id"],
            name=op.f("fk_inscripciones_consentimiento_id_consentimientos"),
        ),
        sa.ForeignKeyConstraint(
            ["franja_id"], ["franjas.id"], name=op.f("fk_inscripciones_franja_id_franjas")
        ),
        sa.ForeignKeyConstraint(
            ["horario_id", "franja_id"],
            ["horarios.id", "horarios.franja_id"],
            name="fk_inscripciones_horario_franja",
        ),
        sa.ForeignKeyConstraint(
            ["nivel_id"], ["niveles.id"], name=op.f("fk_inscripciones_nivel_id_niveles")
        ),
        sa.ForeignKeyConstraint(
            ["periodo_id"], ["periodos.id"], name=op.f("fk_inscripciones_periodo_id_periodos")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_inscripciones")),
        sa.UniqueConstraint("codigo_carnet", name=op.f("uq_inscripciones_codigo_carnet")),
    )
    op.create_index(
        op.f("ix_inscripciones_alumno_id"), "inscripciones", ["alumno_id"], unique=False
    )
    op.create_index(
        "ix_inscripciones_franja_periodo_estado",
        "inscripciones",
        ["franja_id", "periodo_id", "estado"],
        unique=False,
    )
    op.create_index(
        "ix_inscripciones_horario_estado", "inscripciones", ["horario_id", "estado"], unique=False
    )
    op.create_index(
        "ix_inscripciones_reserva_pendiente",
        "inscripciones",
        ["reserva_expira_en"],
        unique=False,
        postgresql_where=sa.text("estado = 'pendiente_pago'"),
    )
    op.create_index(
        "ux_inscripcion_activa",
        "inscripciones",
        ["alumno_id", "periodo_id"],
        unique=True,
        postgresql_where=sa.text(
            "estado IN ('pendiente_pago', 'pendiente_examen', 'matriculada', 'en_revision')"
        ),
    )
    op.create_table(
        "pagos",
        sa.Column("inscripcion_id", sa.BigInteger(), nullable=False),
        sa.Column("medio", sa.String(length=20), nullable=False),
        sa.Column("monto_centimos", sa.Integer(), nullable=False),
        sa.Column("monto_confirmado_centimos", sa.Integer(), nullable=True),
        sa.Column("estado", sa.String(length=12), nullable=False),
        sa.Column("mp_payment_id", sa.String(length=30), nullable=True),
        sa.Column("mp_status_detail", sa.String(length=60), nullable=True),
        sa.Column(
            "idempotency_key",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("numero_operacion", sa.String(length=20), nullable=True),
        sa.Column("fecha_operacion", sa.Date(), nullable=True),
        sa.Column("registrado_por", sa.BigInteger(), nullable=True),
        sa.Column("aprobado_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column("motivo_devolucion", sa.String(length=200), nullable=True),
        sa.Column("operacion_devolucion", sa.String(length=30), nullable=True),
        sa.Column("devuelto_por", sa.BigInteger(), nullable=True),
        sa.Column("devuelto_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "creado_en", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column(
            "actualizado_en",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.CheckConstraint(
            "NOT (medio IN ('yape_directo', 'transferencia')) OR (numero_operacion IS NOT NULL AND fecha_operacion IS NOT NULL AND registrado_por IS NOT NULL)",
            name=op.f("ck_pagos_manual"),
        ),
        sa.CheckConstraint(
            "estado <> 'devuelto' OR (devuelto_por IS NOT NULL AND devuelto_en IS NOT NULL AND operacion_devolucion IS NOT NULL)",
            name=op.f("ck_pagos_devuelto"),
        ),
        sa.CheckConstraint(
            "estado IN ('pendiente', 'aprobado', 'rechazado', 'por_devolver', 'devuelto')",
            name=op.f("ck_pagos_estado"),
        ),
        sa.CheckConstraint(
            "medio IN ('yape_directo', 'transferencia') OR estado IN ('pendiente', 'rechazado') OR mp_payment_id IS NOT NULL",
            name=op.f("ck_pagos_pasarela"),
        ),
        sa.CheckConstraint(
            "medio IN ('yape_pasarela', 'tarjeta_pasarela', 'yape_directo', 'transferencia')",
            name=op.f("ck_pagos_medio"),
        ),
        sa.CheckConstraint(
            "numero_operacion ~ '^[0-9]{6,20}$'", name=op.f("ck_pagos_numero_operacion")
        ),
        sa.CheckConstraint("monto_centimos > 0", name=op.f("ck_pagos_monto")),
        sa.ForeignKeyConstraint(
            ["devuelto_por"], ["usuarios.id"], name=op.f("fk_pagos_devuelto_por_usuarios")
        ),
        sa.ForeignKeyConstraint(
            ["inscripcion_id"],
            ["inscripciones.id"],
            name=op.f("fk_pagos_inscripcion_id_inscripciones"),
        ),
        sa.ForeignKeyConstraint(
            ["registrado_por"], ["usuarios.id"], name=op.f("fk_pagos_registrado_por_usuarios")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_pagos")),
        sa.UniqueConstraint("idempotency_key", name=op.f("uq_pagos_idempotency_key")),
        sa.UniqueConstraint("mp_payment_id", name=op.f("uq_pagos_mp_payment_id")),
    )
    op.create_index(op.f("ix_pagos_inscripcion_id"), "pagos", ["inscripcion_id"], unique=False)
    op.create_index(
        "ix_pagos_por_devolver",
        "pagos",
        ["estado"],
        unique=False,
        postgresql_where=sa.text("estado = 'por_devolver'"),
    )
    op.create_index(
        "ux_pagos_aprobado",
        "pagos",
        ["inscripcion_id"],
        unique=True,
        postgresql_where=sa.text("estado = 'aprobado'"),
    )
    op.create_index(
        "ux_pagos_operacion",
        "pagos",
        ["medio", "numero_operacion"],
        unique=True,
        postgresql_where=sa.text("medio IN ('yape_directo', 'transferencia')"),
    )

    # actualizado_en automático, también en UPDATE masivos y SQL directo (§4.2).
    op.execute(
        """
        CREATE FUNCTION fn_actualizado_en() RETURNS trigger AS $$
        BEGIN NEW.actualizado_en = now(); RETURN NEW; END $$ LANGUAGE plpgsql
        """
    )
    for tabla in ("inscripciones", "pagos"):
        op.execute(
            f"CREATE TRIGGER tg_{tabla}_actualizado BEFORE UPDATE ON {tabla}"
            " FOR EACH ROW EXECUTE FUNCTION fn_actualizado_en()"
        )


def downgrade() -> None:
    op.drop_index(
        "ux_pagos_operacion",
        table_name="pagos",
        postgresql_where=sa.text("medio IN ('yape_directo', 'transferencia')"),
    )
    op.drop_index(
        "ux_pagos_aprobado", table_name="pagos", postgresql_where=sa.text("estado = 'aprobado'")
    )
    op.drop_index(
        "ix_pagos_por_devolver",
        table_name="pagos",
        postgresql_where=sa.text("estado = 'por_devolver'"),
    )
    op.drop_index(op.f("ix_pagos_inscripcion_id"), table_name="pagos")
    op.drop_table("pagos")
    op.drop_index(
        "ux_inscripcion_activa",
        table_name="inscripciones",
        postgresql_where=sa.text(
            "estado IN ('pendiente_pago', 'pendiente_examen', 'matriculada', 'en_revision')"
        ),
    )
    op.drop_index(
        "ix_inscripciones_reserva_pendiente",
        table_name="inscripciones",
        postgresql_where=sa.text("estado = 'pendiente_pago'"),
    )
    op.drop_index("ix_inscripciones_horario_estado", table_name="inscripciones")
    op.drop_index("ix_inscripciones_franja_periodo_estado", table_name="inscripciones")
    op.drop_index(op.f("ix_inscripciones_alumno_id"), table_name="inscripciones")
    op.drop_table("inscripciones")
    op.drop_index(op.f("ix_horarios_canchas_cancha_id"), table_name="horarios_canchas")
    op.drop_table("horarios_canchas")
    op.drop_index(op.f("ix_horarios_entrenador_id"), table_name="horarios")
    op.drop_table("horarios")
    op.drop_index(op.f("ix_consentimientos_alumno_id"), table_name="consentimientos")
    op.drop_table("consentimientos")
    op.drop_table("niveles")
    op.drop_table("grupos_dias_detalle")
    op.drop_index(
        "ix_franjas_sede_id_activa", table_name="franjas", postgresql_where=sa.text("activa")
    )
    op.drop_table("franjas")
    op.drop_table("canchas")
    op.drop_index(op.f("ix_alumnos_apoderado_id"), table_name="alumnos")
    op.drop_table("alumnos")
    op.drop_index(op.f("ix_webhook_eventos_mp_payment_id"), table_name="webhook_eventos")
    op.drop_table("webhook_eventos")
    op.drop_table("tarifas")
    op.drop_table("sedes")
    op.drop_table("periodos")
    op.drop_table("grupos_dias")
    op.drop_table("categorias")
    op.execute("DROP FUNCTION fn_actualizado_en()")
    op.execute("DROP EXTENSION IF EXISTS btree_gist")
