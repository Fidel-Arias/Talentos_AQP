"""Catálogo de la academia (diseño de datos v0.2, §3.2).

Lo administra el propietario. Los cupos no se guardan: la capacidad de un horario es
la suma de ``canchas.capacidad`` de sus canchas (3FN, §4.1).
"""

from datetime import date, time

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Time,
    UniqueConstraint,
    false,
    text,
    true,
)
from sqlalchemy.dialects.postgresql import CHAR, ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin
from app.modules.inscripciones.models.enums import Concepto, Sexo, en_sql


class Periodo(IdMixin, Base):
    __tablename__ = "periodos"
    __table_args__ = (
        CheckConstraint("fecha_fin > fecha_inicio_clases", name="fechas"),
        CheckConstraint("minutos_reserva BETWEEN 10 AND 2880", name="minutos_reserva"),
    )

    nombre: Mapped[str] = mapped_column(String(20), unique=True)  # "2027"
    fecha_inicio_clases: Mapped[date] = mapped_column(Date)
    # Último día; también fin de la vigencia del carnet o comprobante.
    fecha_fin: Mapped[date] = mapped_column(Date)
    # Fecha a la que se calcula la edad del alumno para su categoría.
    fecha_corte_edad: Mapped[date] = mapped_column(Date)
    # Plazo de la reserva de cupo mientras se paga (RF-07).
    # Desde la C-19: cuánto se guarda el cupo tras la primera captura, para revisar el pago.
    minutos_reserva: Mapped[int] = mapped_column(SmallInteger, server_default=text("2880"))
    inscripciones_abiertas: Mapped[bool] = mapped_column(Boolean, server_default=false())


class Sede(IdMixin, Base):
    __tablename__ = "sedes"

    nombre: Mapped[str] = mapped_column(String(60), unique=True)
    direccion: Mapped[str | None] = mapped_column(String(200))
    activa: Mapped[bool] = mapped_column(Boolean, server_default=true())


class Cancha(IdMixin, Base):
    __tablename__ = "canchas"
    __table_args__ = (
        UniqueConstraint("sede_id", "nombre"),
        CheckConstraint("capacidad > 0", name="capacidad"),
    )

    sede_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("sedes.id"))
    nombre: Mapped[str] = mapped_column(String(30))
    capacidad: Mapped[int] = mapped_column(SmallInteger, server_default=text("15"))
    activa: Mapped[bool] = mapped_column(Boolean, server_default=true())


class Categoria(IdMixin, Base):
    __tablename__ = "categorias"
    __table_args__ = (
        CheckConstraint("edad_min >= 3", name="edad_min"),
        CheckConstraint("edad_max >= edad_min", name="edad_max"),
        CheckConstraint(f"sexo IN ({en_sql(Sexo)})", name="sexo"),
        CheckConstraint(
            "edad_min_femenino IS NULL OR edad_min_femenino >= edad_min",
            name="edad_min_femenino",
        ),
    )

    nombre: Mapped[str] = mapped_column(String(60), unique=True)
    edad_min: Mapped[int] = mapped_column(SmallInteger)
    edad_max: Mapped[int] = mapped_column(SmallInteger)
    # NULL = mixta. Señoritas = 'F'.
    sexo: Mapped[str | None] = mapped_column(CHAR(1))
    # Solo en mixtas: edad mínima de las mujeres (noche: varones de toda edad y damas
    # desde 18). NULL = la misma edad_min para todos.
    edad_min_femenino: Mapped[int | None] = mapped_column(SmallInteger)


class GrupoDias(IdMixin, Base):
    __tablename__ = "grupos_dias"

    codigo: Mapped[str] = mapped_column(String(10), unique=True)  # "LMV", "MJS"
    nombre: Mapped[str] = mapped_column(String(60))


class GrupoDiasDetalle(Base):
    __tablename__ = "grupos_dias_detalle"
    __table_args__ = (CheckConstraint("dia_semana BETWEEN 1 AND 7", name="dia_semana"),)

    grupo_dias_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("grupos_dias.id", ondelete="CASCADE"), primary_key=True
    )
    # ISO: 1 = lunes. Sirve para calcular la fecha de inicio.
    dia_semana: Mapped[int] = mapped_column(SmallInteger, primary_key=True)


class Nivel(IdMixin, Base):
    __tablename__ = "niveles"

    nombre: Mapped[str] = mapped_column(String(30), unique=True)
    orden: Mapped[int] = mapped_column(SmallInteger, unique=True)
    # Días en que entrena el nivel (E-01.2).
    grupo_dias_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("grupos_dias.id"))


class Franja(IdMixin, Base):
    """Bloque de horas de una sede para una categoría. El turno se deduce de ``hora_inicio``."""

    __tablename__ = "franjas"
    __table_args__ = (
        UniqueConstraint("sede_id", "categoria_id", "hora_inicio"),
        CheckConstraint("hora_fin > hora_inicio", name="horas"),
        # Oferta por sede (RF-01).
        Index("ix_franjas_sede_id_activa", "sede_id", postgresql_where=text("activa")),
    )

    sede_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("sedes.id"))
    categoria_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("categorias.id"))
    hora_inicio: Mapped[time] = mapped_column(Time)
    hora_fin: Mapped[time] = mapped_column(Time)
    activa: Mapped[bool] = mapped_column(Boolean, server_default=true())


class Horario(IdMixin, Base):
    """Franja + grupo de días. Sus canchas definen el cupo."""

    __tablename__ = "horarios"
    __table_args__ = (
        # Destino de la FK compuesta (horario_id, franja_id) de inscripciones.
        UniqueConstraint("id", "franja_id"),
        UniqueConstraint("franja_id", "grupo_dias_id"),
    )

    franja_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("franjas.id"))
    grupo_dias_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("grupos_dias.id"))
    entrenador_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("usuarios.id"), index=True
    )
    activo: Mapped[bool] = mapped_column(Boolean, server_default=true())


class HorarioCancha(Base):
    """Canchas de un horario. Deben ser de la sede de su franja (lo valida el service)."""

    __tablename__ = "horarios_canchas"

    horario_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("horarios.id", ondelete="CASCADE"), primary_key=True
    )
    cancha_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("canchas.id"), primary_key=True, index=True
    )


class Tarifa(IdMixin, Base):
    __tablename__ = "tarifas"
    __table_args__ = (
        CheckConstraint(f"concepto IN ({en_sql(Concepto)})", name="concepto"),
        CheckConstraint("monto_centimos > 0", name="monto"),
        CheckConstraint("vigente_hasta >= vigente_desde", name="vigencia"),
        # Dos tarifas del mismo concepto no se superponen en el tiempo (requiere btree_gist).
        ExcludeConstraint(
            ("concepto", "="),
            (text("daterange(vigente_desde, vigente_hasta, '[]')"), "&&"),
            using="gist",
            name="ex_tarifas_vigencia",
        ),
    )

    concepto: Mapped[str] = mapped_column(String(10))
    monto_centimos: Mapped[int] = mapped_column(Integer)  # 3000 = S/ 30.00
    vigente_desde: Mapped[date] = mapped_column(Date)
    vigente_hasta: Mapped[date | None] = mapped_column(Date)  # NULL = vigente
