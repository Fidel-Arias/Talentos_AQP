"""Alumnos, consentimientos e inscripciones (diseño de datos v0.2, §3.3 y §4.2).

Las reglas que la base de datos sí puede imponer están aquí como CHECK, FK e índices
únicos parciales. Las que cruzan tablas (categoría por edad, canchas de la sede,
días del nivel) las valida el service y tienen su test.
"""

from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    false,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import CHAR
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin
from app.modules.inscripciones.models.enums import (
    ESTADOS_ACTIVOS,
    EstadoInscripcion,
    Parentesco,
    Plan,
    Sexo,
    TallaUniforme,
    en_sql,
)

PATRON_DNI = r"^[0-9]{8}$"
LARGO_CODIGO = 22  # secrets.token_urlsafe(16): 128 bits


class Alumno(IdMixin, Base):
    __tablename__ = "alumnos"
    __table_args__ = (
        CheckConstraint(f"dni ~ '{PATRON_DNI}'", name="dni"),
        CheckConstraint(f"sexo IN ({en_sql(Sexo)})", name="sexo"),
        # Mientras no se anonimice (Ley 29733, §7.2), los datos personales son obligatorios.
        CheckConstraint(
            "anonimizado_en IS NOT NULL OR (nombres IS NOT NULL AND apellidos IS NOT NULL"
            " AND dni IS NOT NULL AND fecha_nacimiento IS NOT NULL)",
            name="datos_personales",
        ),
    )

    apoderado_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("usuarios.id"), index=True)
    nombres: Mapped[str | None] = mapped_column(String(100))
    apellidos: Mapped[str | None] = mapped_column(String(100))
    dni: Mapped[str | None] = mapped_column(CHAR(8), unique=True)
    fecha_nacimiento: Mapped[date | None] = mapped_column(Date)
    sexo: Mapped[str] = mapped_column(CHAR(1))
    anonimizado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Consentimiento(IdMixin, Base):
    """Consentimiento del apoderado para tratar los datos del menor (Ley 29733)."""

    __tablename__ = "consentimientos"
    __table_args__ = (
        CheckConstraint(f"parentesco IN ({en_sql(Parentesco)})", name="parentesco"),
        CheckConstraint("declara_representacion", name="declara_representacion"),
    )

    apoderado_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("usuarios.id"))
    alumno_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("alumnos.id"), index=True)
    parentesco: Mapped[str] = mapped_column(String(10))
    declara_representacion: Mapped[bool] = mapped_column(Boolean)
    version: Mapped[str] = mapped_column(String(10))
    # SHA-256 del texto exacto mostrado al apoderado.
    texto_sha256: Mapped[str] = mapped_column(CHAR(64))
    aceptado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    revocado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


_ACTIVA = f"estado IN ({en_sql(ESTADOS_ACTIVOS)})"


class Inscripcion(IdMixin, Base):
    """Inscripción de un alumno en un periodo. Su ciclo de vida está en el §4.3 del diseño."""

    __tablename__ = "inscripciones"
    __table_args__ = (
        # El horario asignado pertenece a la franja reservada. Asignar siempre
        # ``horario_id`` (no hay relationship que pueda cambiar ``franja_id``).
        ForeignKeyConstraint(
            ["horario_id", "franja_id"],
            ["horarios.id", "horarios.franja_id"],
            name="fk_inscripciones_horario_franja",
        ),
        CheckConstraint(f"estado IN ({en_sql(EstadoInscripcion)})", name="estado"),
        CheckConstraint(f"plan IN ({en_sql(Plan)})", name="plan"),
        CheckConstraint("monto_matricula_centimos >= 0", name="monto_matricula"),
        CheckConstraint("monto_plan_centimos >= 0", name="monto_plan"),
        CheckConstraint("monto_uniforme_centimos >= 0", name="monto_uniforme"),
        CheckConstraint(f"talla_uniforme IN ({en_sql(TallaUniforme)})", name="talla_uniforme"),
        CheckConstraint(f"length(codigo_carnet) = {LARGO_CODIGO}", name="codigo_carnet"),
        # Coherencia del ciclo de vida (§4.2).
        CheckConstraint(
            f"estado <> '{EstadoInscripcion.MATRICULADA}'"
            " OR (horario_id IS NOT NULL AND nivel_id IS NOT NULL)",
            name="matriculada",
        ),
        CheckConstraint(
            f"estado <> '{EstadoInscripcion.EN_REVISION}' OR nivel_id IS NOT NULL",
            name="revision",
        ),
        CheckConstraint(
            "estado NOT IN ("
            + en_sql(
                (
                    EstadoInscripcion.PENDIENTE_EXAMEN,
                    EstadoInscripcion.MATRICULADA,
                    EstadoInscripcion.EN_REVISION,
                )
            )
            + ") OR codigo_carnet IS NOT NULL",
            name="carnet",
        ),
        CheckConstraint("NOT es_renovacion OR nivel_id IS NOT NULL", name="renovacion"),
        CheckConstraint(
            f"estado <> '{EstadoInscripcion.ANULADA}'"
            " OR btrim(coalesce(motivo_anulacion, '')) <> ''",
            name="anulada",
        ),
        # Matrícula única: una inscripción activa por alumno y periodo (RF-05).
        Index(
            "ux_inscripcion_activa",
            "alumno_id",
            "periodo_id",
            unique=True,
            postgresql_where=text(_ACTIVA),
        ),
        # Ocupación de la franja y del horario (§4.5): las consultas más frecuentes.
        Index("ix_inscripciones_franja_periodo_estado", "franja_id", "periodo_id", "estado"),
        Index("ix_inscripciones_horario_estado", "horario_id", "estado"),
        # Limpieza de reservas vencidas.
        Index(
            "ix_inscripciones_reserva_pendiente",
            "reserva_expira_en",
            postgresql_where=text(f"estado = '{EstadoInscripcion.PENDIENTE_PAGO}'"),
        ),
    )

    alumno_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("alumnos.id"), index=True)
    periodo_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("periodos.id"))
    franja_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("franjas.id"))
    # Alumno nuevo: se asigna tras el examen. Renovación: al inscribir.
    horario_id: Mapped[int | None] = mapped_column(BigInteger)
    # Nivel vigente: del examen, heredado del periodo anterior o por un cambio aprobado.
    nivel_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("niveles.id"))
    es_renovacion: Mapped[bool] = mapped_column(Boolean, server_default=false())
    consentimiento_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("consentimientos.id"))
    plan: Mapped[str] = mapped_column(String(10))
    # Foto del precio al inscribirse: si cambia la tarifa, lo cobrado no cambia.
    monto_matricula_centimos: Mapped[int] = mapped_column(Integer)
    monto_plan_centimos: Mapped[int] = mapped_column(Integer)
    # 0 = no compró uniforme con la matrícula.
    monto_uniforme_centimos: Mapped[int] = mapped_column(
        Integer, default=0, server_default=text("0")
    )
    talla_uniforme: Mapped[str | None] = mapped_column(String(2))
    # Primer día que se presenta. Para alumnos nuevos es el día del examen (RF-12).
    fecha_inicio: Mapped[date] = mapped_column(Date)
    estado: Mapped[str] = mapped_column(String(20))
    reserva_expira_en: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # Código del carnet o comprobante. Se genera al pagar.
    codigo_carnet: Mapped[str | None] = mapped_column(String(32), unique=True)
    motivo_anulacion: Mapped[str | None] = mapped_column(String(300))
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Lo actualiza el trigger tg_inscripciones_actualizado (también en SQL directo).
    actualizado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    @property
    def monto_total_centimos(self) -> int:
        """Lo que la familia debe pagar: el único lugar donde se suma."""
        return (
            self.monto_matricula_centimos + self.monto_plan_centimos + self.monto_uniforme_centimos
        )
