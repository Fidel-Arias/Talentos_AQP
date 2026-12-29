"""Ayudas compartidas por los tests de inscripciones (VG-8) y del panel admin (VG-11).

Usan el catálogo inicial de la migración de datos: en cada sede, cada franja de la
mañana tiene 2 horarios (LMV y MJS) con las canchas 1 y 2, es decir, 60 cupos.
"""

import secrets
from typing import Any

from sqlalchemy import text

from app.db.session import SessionLocal
from app.modules.auth.models import Rol, Usuario
from app.modules.auth.seguridad import emitir_access_token
from app.modules.inscripciones import consentimiento

CAPACIDAD = 60
CAPACIDAD_DIAS = 30  # mañana: cada grupo de días (L-M-V o M-J-S), 2 canchas x 15
URL = "/api/v1/inscripciones"


def usuario(rol: Rol = Rol.APODERADO) -> tuple[int, dict[str, str]]:
    """Crea un usuario y devuelve su id y la cabecera Authorization."""
    with SessionLocal() as db:
        usuario = Usuario(
            email=f"{secrets.token_hex(6)}@ejemplo.pe",
            password_hash="x",
            nombres="Rosa",
            apellidos="Quispe",
            rol=rol,
        )
        db.add(usuario)
        db.commit()
        usuario_id = usuario.id
    token = emitir_access_token(usuario_id, rol).token
    return usuario_id, {"Authorization": f"Bearer {token}"}


def franja_id(sede: str = "Don Bosco", categoria: str = "Señoritas 13–17") -> int:
    with SessionLocal() as db:
        franja_id = db.scalar(
            text(
                "SELECT f.id FROM franjas f JOIN sedes s ON s.id = f.sede_id"
                " JOIN categorias c ON c.id = f.categoria_id"
                " WHERE s.nombre = :sede AND c.nombre = :categoria"
            ),
            {"sede": sede, "categoria": categoria},
        )
    assert franja_id is not None
    return int(franja_id)


def nivel_id(nombre: str = "Básico") -> int:
    with SessionLocal() as db:
        valor = db.scalar(text("SELECT id FROM niveles WHERE nombre = :n"), {"n": nombre})
    assert valor is not None
    return int(valor)


def llenar(
    periodo_id: int,
    franja_id: int,
    n: int,
    estado: str,
    minutos: int = 30,
    dias: str | None = None,
) -> None:
    """Inserta ``n`` inscripciones de otros alumnos en la franja (``minutos`` < 0: vencidas).

    Con ``dias`` ("LMV" o "MJS") quedan en ese horario; sin ``dias``, sin horario (como las
    hechas antes de elegir nivel, que cuentan en todos los grupos de días). Las
    ``matriculada`` llevan horario y nivel: el CHECK lo exige.
    """
    with SessionLocal() as db:
        db.execute(
            text(
                """
                WITH ap AS (
                  INSERT INTO usuarios (email, password_hash, nombres, apellidos, rol)
                  VALUES (:correo, 'x', 'Relleno', 'Relleno', 'apoderado') RETURNING id
                ), al AS (
                  INSERT INTO alumnos (apoderado_id, nombres, apellidos, dni,
                                       fecha_nacimiento, sexo)
                  SELECT ap.id, 'A', 'B', (:base + g)::text, DATE '2013-05-10', 'F'
                  FROM ap, generate_series(1, :n) g RETURNING id, apoderado_id
                ), co AS (
                  INSERT INTO consentimientos (apoderado_id, alumno_id, parentesco,
                                               declara_representacion, version, texto_sha256)
                  SELECT apoderado_id, id, 'madre', true, '2027-01', repeat('a', 64) FROM al
                  RETURNING id, alumno_id
                )
                INSERT INTO inscripciones (alumno_id, periodo_id, franja_id, consentimiento_id,
                  plan, monto_matricula_centimos, monto_plan_centimos, fecha_inicio, estado,
                  reserva_expira_en, codigo_carnet, horario_id, nivel_id)
                SELECT alumno_id, :periodo, :franja, id, 'mensual', 3000, 17000,
                  DATE '2027-03-01', CAST(:estado AS varchar),
                  now() + make_interval(mins => CAST(:minutos AS int)),
                  CASE WHEN CAST(:estado AS varchar) <> 'pendiente_pago'
                       THEN substr(md5(random()::text || alumno_id), 1, 22) END,
                  (SELECT ho.id FROM horarios ho JOIN grupos_dias g ON g.id = ho.grupo_dias_id
                   WHERE ho.franja_id = :franja
                     AND g.codigo = CAST(:dias AS varchar)
                     OR (ho.franja_id = :franja AND CAST(:dias AS varchar) IS NULL
                         AND CAST(:estado AS varchar) = 'matriculada')
                   ORDER BY ho.id LIMIT 1),
                  (SELECT n.id FROM niveles n JOIN grupos_dias g ON g.id = n.grupo_dias_id
                   WHERE g.codigo = CAST(:dias AS varchar)
                      OR (CAST(:dias AS varchar) IS NULL
                          AND CAST(:estado AS varchar) = 'matriculada')
                   ORDER BY n.orden LIMIT 1)
                FROM co
                """
            ),
            {
                "correo": f"{secrets.token_hex(6)}@relleno.pe",
                "base": 90_000_000 + secrets.randbelow(9_000_000),
                "n": n,
                "periodo": periodo_id,
                "franja": franja_id,
                "estado": estado,
                "minutos": minutos,
                "dias": dias,
            },
        )
        db.commit()


def cuerpo(**cambios: Any) -> dict[str, Any]:
    alumno = {
        "nombres": "Ana Lucía",
        "apellidos": "Pérez Quispe",
        "dni": "71234512",
        "fecha_nacimiento": "2013-05-10",  # 13 años al 01/03/2027
        "sexo": "F",
    }
    alumno.update(cambios.pop("alumno", {}))
    cuerpo: dict[str, Any] = {
        "alumno": alumno,
        "franja_id": franja_id(),
        "nivel_id": nivel_id(),
        "plan": "mensual",
        "consentimiento": {
            "parentesco": "madre",
            "declara_representacion": True,
            "version": consentimiento.VERSION_VIGENTE,
        },
    }
    cuerpo.update(cambios)
    return cuerpo


def vencer(inscripcion_id: int) -> None:
    with SessionLocal() as db:
        db.execute(
            text(
                "UPDATE inscripciones SET reserva_expira_en = now() - interval '1 minute'"
                " WHERE id = :id"
            ),
            {"id": inscripcion_id},
        )
        db.commit()
