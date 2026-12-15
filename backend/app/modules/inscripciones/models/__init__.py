"""Modelos del módulo de inscripción y matrícula (Entrega 1, Jira VG-5).

Tablas del diseño de datos v0.2 que entran en la Entrega 1. Quedan para migraciones
posteriores: examenes_rendimiento, cambios_sugeridos, notificaciones y auditoria.
"""

from app.modules.inscripciones.models.captura import CapturaPago
from app.modules.inscripciones.models.catalogo import (
    Cancha,
    Categoria,
    Franja,
    GrupoDias,
    GrupoDiasDetalle,
    Horario,
    HorarioCancha,
    Nivel,
    Periodo,
    Sede,
    Tarifa,
)
from app.modules.inscripciones.models.inscripcion import Alumno, Consentimiento, Inscripcion
from app.modules.inscripciones.models.pago import Pago, WebhookEvento

__all__ = [
    "Alumno",
    "Cancha",
    "CapturaPago",
    "Categoria",
    "Consentimiento",
    "Franja",
    "GrupoDias",
    "GrupoDiasDetalle",
    "Horario",
    "HorarioCancha",
    "Inscripcion",
    "Nivel",
    "Pago",
    "Periodo",
    "Sede",
    "Tarifa",
    "WebhookEvento",
]
