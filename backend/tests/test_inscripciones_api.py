"""API de oferta e inscripción con reserva de cupo (VG-8).

Usan el catálogo inicial de la migración de datos: en cada sede, cada franja de la
mañana tiene 2 horarios (LMV y MJS) con las canchas 1 y 2, es decir, 60 cupos.
"""

import threading
from collections.abc import Callable, Iterator
from datetime import date, datetime, time
from pathlib import Path
from typing import Any

import ayudas as h
import pytest
from ayudas import CAPACIDAD, CAPACIDAD_DIAS, URL
from fastapi.testclient import TestClient
from sqlalchemy import select, text

from app.db.session import SessionLocal
from app.main import create_app
from app.modules.auth.models import Rol
from app.modules.inscripciones import consentimiento
from app.modules.inscripciones.models import Consentimiento, Inscripcion, Periodo
from app.modules.inscripciones.service import ZONA_LIMA, fecha_de_inicio, hoy_en_lima

# --- Oferta -------------------------------------------------------------------------------


@pytest.mark.usefixtures("periodo")
def test_oferta(client: TestClient) -> None:
    respuesta = client.get(f"{URL}/oferta")
    assert respuesta.status_code == 200
    oferta = respuesta.json()

    assert oferta["periodo"] == {
        "nombre": "2027",
        "fecha_inicio_clases": "2027-03-01",
        "fecha_corte_edad": "2027-03-01",
        "minutos_reserva": 30,
        "inscripciones_abiertas": True,
    }
    assert oferta["tarifas"] == {
        "matricula": 3500,
        "mensual": 17500,
        "semestral": None,
        "anual": None,
        "uniforme": 9000,
    }
    assert [s["nombre"] for s in oferta["sedes"]] == ["Don Bosco", "Cayma"]
    senoritas = next(c for c in oferta["categorias"] if c["nombre"] == "Señoritas 13–17")
    assert (senoritas["edad_min"], senoritas["edad_max"], senoritas["sexo"]) == (13, 17, "F")
    assert senoritas["edad_min_femenino"] is None
    noche = next(c for c in oferta["categorias"] if c["nombre"] == "Varones y damas mayores")
    assert (noche["edad_min"], noche["edad_max"], noche["sexo"]) == (6, 99, None)
    assert noche["edad_min_femenino"] == 18
    assert [(n["nombre"], n["dias"]["codigo"]) for n in oferta["niveles"]] == [
        ("Básico", "MJS"),
        ("Intermedio", "MJS"),
        ("Avanzado", "LMV"),
    ]
    # 6 de mañana + 3 de tarde + 1 de noche (varones de toda edad y damas desde 18).
    assert len(oferta["franjas"]) == 10
    franja = next(f for f in oferta["franjas"] if f["id"] == h.franja_id())
    assert franja == {
        "id": franja["id"],
        "sede_id": oferta["sedes"][0]["id"],
        "categoria_id": senoritas["id"],
        "hora_inicio": "08:00",
        "hora_fin": "09:30",
        "turno": "manana",
        "cupos_libres": CAPACIDAD,
        "horarios": franja["horarios"],
    }
    # Cupos por grupo de días: 2 canchas × 15 = 30 en cada uno (el nivel decide cuál).
    assert [(x["dias"]["codigo"], x["cupos_libres"]) for x in franja["horarios"]] == [
        ("LMV", 30),
        ("MJS", 30),
    ]


def test_cupos_libres_descuentan_lo_ocupado_pero_no_las_reservas_vencidas(
    client: TestClient, periodo: int
) -> None:
    franja_id = h.franja_id()
    h.llenar(periodo, franja_id, 5, "pendiente_examen")
    h.llenar(periodo, franja_id, 3, "pendiente_pago")  # reservas vigentes
    h.llenar(periodo, franja_id, 4, "pendiente_pago", minutos=-1)  # vencidas: no ocupan
    h.llenar(periodo, franja_id, 2, "vencida")

    franjas = client.get(f"{URL}/oferta").json()["franjas"]
    cupos = {f["id"]: f["cupos_libres"] for f in franjas}
    assert cupos[franja_id] == CAPACIDAD - 8
    assert cupos[h.franja_id(sede="Cayma")] == CAPACIDAD


def test_oferta_sin_periodo(client: TestClient) -> None:
    respuesta = client.get(f"{URL}/oferta")
    assert respuesta.status_code == 404
    assert respuesta.json()["codigo"] == "NO_ENCONTRADO"


# --- Sugerencias --------------------------------------------------------------------------


@pytest.mark.usefixtures("periodo")
@pytest.mark.parametrize(
    ("fecha_nacimiento", "sexo", "edad", "categorias", "franjas"),
    [
        # Mañana: una franja por sede (2). Tarde: solo Don Bosco (1).
        # Señoritas: mañana en las dos sedes y tarde en Don Bosco.
        ("2014-01-10", "F", 13, ["Señoritas 13–17", "Señoritas 12–14"], 3),
        ("2014-01-10", "M", 13, ["Varones y damas mayores"], 1),  # varón: solo la noche
        ("2010-03-01", "F", 17, ["Señoritas 13–17", "Señoritas 15–17"], 3),  # cumple 17 al corte
        ("2010-03-02", "F", 16, ["Señoritas 13–17", "Señoritas 15–17"], 3),
        ("2000-01-01", "M", 27, ["Varones y damas mayores"], 1),  # noche, solo Don Bosco
        ("2000-01-01", "F", 27, ["Varones y damas mayores"], 1),  # damas desde 18 (VG-38)
        ("2009-03-01", "F", 18, ["Varones y damas mayores"], 1),  # cumple 18 al corte
        ("2009-03-02", "F", 17, ["Señoritas 13–17", "Señoritas 15–17"], 3),  # 17: no noche
        # 6 años: mañana, tarde o noche (la noche admite varones de toda edad).
        ("2021-01-01", "M", 6, ["Niños 6–9", "Niños 6–11", "Varones y damas mayores"], 4),
        ("2022-01-01", "M", 5, [], 0),  # 5 años: aún no tiene categoría (afiche: 06-09)
        ("2019-06-01", "M", 7, ["Niños 6–9", "Niños 6–11", "Varones y damas mayores"], 4),
        ("2019-06-01", "F", 7, ["Niños 6–9", "Niños 6–11"], 3),  # niña: no la noche
        ("2016-02-28", "F", 11, ["Niños 10–12", "Niños 6–11"], 3),
        # 12 años: ya no entra a la tarde; como varón, sí a la noche.
        ("2014-06-01", "M", 12, ["Niños 10–12", "Varones y damas mayores"], 3),
        ("2023-01-01", "F", 4, [], 0),
    ],
)
def test_sugerencia_por_edad_y_sexo(
    client: TestClient,
    fecha_nacimiento: str,
    sexo: str,
    edad: int,
    categorias: list[str],
    franjas: int,
) -> None:
    respuesta = client.get(
        f"{URL}/oferta/sugerencias", params={"fecha_nacimiento": fecha_nacimiento, "sexo": sexo}
    )
    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert datos["edad"] == edad
    assert sorted(c["nombre"] for c in datos["categorias"]) == sorted(categorias)
    assert len(datos["franjas"]) == franjas
    ids = {c["id"] for c in datos["categorias"]}
    assert {f["categoria_id"] for f in datos["franjas"]} <= ids


@pytest.mark.usefixtures("periodo")
def test_franja_de_la_tarde_solo_en_don_bosco(client: TestClient) -> None:
    oferta = client.get(f"{URL}/oferta").json()
    sedes = {s["id"]: s["nombre"] for s in oferta["sedes"]}
    tarde = [f for f in oferta["franjas"] if f["turno"] == "tarde"]
    assert [(sedes[f["sede_id"]], f["hora_inicio"][:5], f["hora_fin"][:5]) for f in tarde] == [
        ("Don Bosco", "13:30", "15:00"),
        ("Don Bosco", "15:00", "16:30"),
        ("Don Bosco", "16:30", "18:00"),
    ]
    # Don Bosco usa sus 4 canchas en la tarde: 60 cupos por grupo de días (4 x 15).
    assert all(f["cupos_libres"] == 120 for f in tarde)
    # La noche (varones y damas mayores), solo en Don Bosco.
    noche = [f for f in oferta["franjas"] if f["turno"] == "noche"]
    assert [(sedes[f["sede_id"]], f["hora_inicio"][:5]) for f in noche] == [("Don Bosco", "18:00")]


def test_sugerencias_omiten_franjas_sin_cupo(client: TestClient, periodo: int) -> None:
    h.llenar(periodo, h.franja_id(), CAPACIDAD, "pendiente_examen")
    datos = client.get(
        f"{URL}/oferta/sugerencias", params={"fecha_nacimiento": "2014-01-10", "sexo": "F"}
    ).json()
    # Queda la mañana de Cayma y la tarde de 12 a 14 en Don Bosco.
    assert h.franja_id() not in [f["id"] for f in datos["franjas"]]
    assert h.franja_id(sede="Cayma") in [f["id"] for f in datos["franjas"]]


# --- Crear inscripción --------------------------------------------------------------------


@pytest.mark.usefixtures("periodo")
def test_inscripcion_correcta(client: TestClient, apoderado: tuple[int, dict[str, str]]) -> None:
    _, cabecera = apoderado
    respuesta = client.post(URL, json=h.cuerpo(), headers=cabecera)

    assert respuesta.status_code == 201, respuesta.json()
    datos = respuesta.json()
    expira = datetime.fromisoformat(datos.pop("reserva_expira_en"))
    # Se paga el mismo día: vence al final de hoy en Lima (C-19).
    assert expira.astimezone(ZONA_LIMA) == datetime.combine(hoy_en_lima(), time.max, ZONA_LIMA)
    assert datos == {
        "id": datos["id"],
        "codigo": f"INS-{datos['id']:04d}",
        "periodo": "2027",
        "alumno": {
            "nombres": "Ana Lucía",
            "apellidos": "Pérez Quispe",
            "dni_enmascarado": "7•••••12",
        },
        "sede": "Don Bosco",
        "categoria": "Señoritas 13–17",
        "hora_inicio": "08:00",
        "hora_fin": "09:30",
        "plan": "mensual",
        "estado": "pendiente_pago",
        "nivel": "Básico",  # lo eligió el apoderado; el examen puede corregirlo
        "dias": "Martes, jueves y sábado",
        "monto_matricula_centimos": 3500,
        "monto_plan_centimos": 17500,
        "monto_uniforme_centimos": 0,
        "talla_uniforme": None,
        "monto_total_centimos": 21000,
        "fecha_inicio": "2027-03-01",
        "motivo_anulacion": None,
        "capturas": [],
    }

    # El cupo queda reservado y el consentimiento guarda la huella del texto aceptado.
    cupos = {f["id"]: f["cupos_libres"] for f in client.get(f"{URL}/oferta").json()["franjas"]}
    assert cupos[h.franja_id()] == CAPACIDAD - 1
    with SessionLocal() as db:
        registro = db.scalars(select(Consentimiento)).one()
    assert registro.version == consentimiento.VERSION_VIGENTE
    assert registro.texto_sha256 == consentimiento.huella(consentimiento.VERSION_VIGENTE)


def test_cupo_agotado(
    client: TestClient, periodo: int, apoderado: tuple[int, dict[str, str]]
) -> None:
    h.llenar(periodo, h.franja_id(), CAPACIDAD - 10, "pendiente_examen")
    h.llenar(periodo, h.franja_id(), 10, "pendiente_pago")
    respuesta = client.post(URL, json=h.cuerpo(), headers=apoderado[1])
    assert respuesta.status_code == 409
    assert respuesta.json() == {
        "codigo": "CUPO_AGOTADO",
        "mensaje": "Ya no hay cupos para ese nivel en la franja elegida.",
    }


def _ocupar_horario(periodo: int, franja: int, dias: str, n: int) -> None:
    """``n`` inscripciones pagadas de otros alumnos en el horario de esos días."""
    h.llenar(periodo, franja, n, "pendiente_examen", dias=dias)


def test_el_cupo_es_por_grupo_de_dias(
    client: TestClient, periodo: int, apoderado: tuple[int, dict[str, str]]
) -> None:
    """Mañana: 30 por grupo de días. Lleno M-J-S, Básico no entra pero Avanzado (L-M-V) sí."""
    franja = h.franja_id()
    _ocupar_horario(periodo, franja, "MJS", 30)

    oferta = client.get(f"{URL}/oferta").json()
    cupos = next(f for f in oferta["franjas"] if f["id"] == franja)["horarios"]
    assert {x["dias"]["codigo"]: x["cupos_libres"] for x in cupos} == {"MJS": 0, "LMV": 30}

    basico = client.post(URL, json=h.cuerpo(), headers=apoderado[1])
    assert basico.status_code == 409
    assert basico.json()["codigo"] == "CUPO_AGOTADO"

    avanzado = client.post(
        URL, json=h.cuerpo(nivel_id=h.nivel_id("Avanzado")), headers=apoderado[1]
    )
    assert avanzado.status_code == 201, avanzado.json()
    assert avanzado.json()["dias"] == "Lunes, miércoles y viernes"


def test_sin_dias_asignados_resta_de_los_dos_grupos(
    client: TestClient, periodo: int, apoderado: tuple[int, dict[str, str]]
) -> None:
    """Una inscripción anterior al nivel (sin horario) puede terminar en L-M-V o en M-J-S."""
    franja = h.franja_id()
    h.llenar(periodo, franja, 1, "pendiente_examen")  # sin horario (dias=None)
    oferta = client.get(f"{URL}/oferta").json()
    publica = next(f for f in oferta["franjas"] if f["id"] == franja)
    assert publica["cupos_libres"] == 59
    assert {x["dias"]["codigo"]: x["cupos_libres"] for x in publica["horarios"]} == {
        "LMV": 29,
        "MJS": 29,
    }
    # Con 29 de M-J-S ocupados, esa inscripción sin días completa el grupo.
    _ocupar_horario(periodo, franja, "MJS", 29)
    basico = client.post(URL, json=h.cuerpo(), headers=apoderado[1])
    assert basico.status_code == 409


def _activar_horario_lmv(activo: bool) -> None:
    with SessionLocal() as db:
        db.execute(
            text(
                "UPDATE horarios SET activo = :activo FROM grupos_dias g"
                " WHERE g.id = horarios.grupo_dias_id AND g.codigo = 'LMV'"
                " AND horarios.franja_id = :franja"
            ),
            {"franja": h.franja_id(), "activo": activo},
        )
        db.commit()


def test_nivel_sin_horario_en_la_franja(
    client: TestClient, periodo: int, apoderado: tuple[int, dict[str, str]]
) -> None:
    _activar_horario_lmv(False)
    try:
        respuesta = client.post(
            URL, json=h.cuerpo(nivel_id=h.nivel_id("Avanzado")), headers=apoderado[1]
        )
    finally:
        _activar_horario_lmv(True)  # el catálogo es compartido por todos los tests
    assert respuesta.status_code == 422
    assert respuesta.json()["codigo"] == "NIVEL_SIN_HORARIO"


@pytest.mark.usefixtures("periodo")
def test_nivel_inexistente(client: TestClient, apoderado: tuple[int, dict[str, str]]) -> None:
    respuesta = client.post(URL, json=h.cuerpo(nivel_id=999999), headers=apoderado[1])
    assert respuesta.status_code == 404


def test_las_reservas_vencidas_no_ocupan_cupo(
    client: TestClient, periodo: int, apoderado: tuple[int, dict[str, str]]
) -> None:
    # Básico entrena M-J-S: queda un cupo en ese grupo de días.
    h.llenar(periodo, h.franja_id(), CAPACIDAD_DIAS - 1, "pendiente_examen", dias="MJS")
    h.llenar(periodo, h.franja_id(), 5, "pendiente_pago", minutos=-1)
    respuesta = client.post(URL, json=h.cuerpo(), headers=apoderado[1])
    assert respuesta.status_code == 201


@pytest.mark.usefixtures("periodo")
def test_matricula_duplicada(client: TestClient, apoderado: tuple[int, dict[str, str]]) -> None:
    _, cabecera = apoderado
    assert client.post(URL, json=h.cuerpo(), headers=cabecera).status_code == 201

    # Aunque elija otra franja compatible, ya tiene una inscripción activa en el periodo.
    otra = h.cuerpo(franja_id=h.franja_id(sede="Cayma"))
    respuesta = client.post(URL, json=otra, headers=cabecera)
    assert respuesta.status_code == 409
    assert respuesta.json()["codigo"] == "MATRICULA_DUPLICADA"


@pytest.mark.usefixtures("periodo")
def test_reserva_vencida_permite_reintentar_con_el_mismo_alumno(
    client: TestClient, apoderado: tuple[int, dict[str, str]]
) -> None:
    _, cabecera = apoderado
    primera = client.post(URL, json=h.cuerpo(), headers=cabecera).json()
    h.vencer(primera["id"])

    segunda = client.post(URL, json=h.cuerpo(alumno={"nombres": "Ana"}), headers=cabecera)
    assert segunda.status_code == 201
    assert segunda.json()["alumno"]["nombres"] == "Ana"
    with SessionLocal() as db:
        filas = db.execute(
            select(Inscripcion.alumno_id, Inscripcion.estado).order_by(Inscripcion.id)
        )
        (alumno_1, estado_1), (alumno_2, estado_2) = filas.all()
    assert alumno_1 == alumno_2  # reutiliza al alumno por su DNI
    assert (estado_1, estado_2) == ("vencida", "pendiente_pago")


@pytest.mark.usefixtures("periodo")
def test_dni_de_un_alumno_de_otro_apoderado(
    client: TestClient, apoderado: tuple[int, dict[str, str]]
) -> None:
    assert client.post(URL, json=h.cuerpo(), headers=apoderado[1]).status_code == 201

    _, otro = h.usuario()
    respuesta = client.post(URL, json=h.cuerpo(), headers=otro)
    assert respuesta.status_code == 409
    assert respuesta.json()["codigo"] == "ALUMNO_YA_REGISTRADO"
    assert "DNI" in respuesta.json()["mensaje"]


@pytest.mark.usefixtures("periodo")
def test_categoria_incompatible(client: TestClient, apoderado: tuple[int, dict[str, str]]) -> None:
    # Un varón de 13 años no entra en Señoritas 13–17.
    respuesta = client.post(URL, json=h.cuerpo(alumno={"sexo": "M"}), headers=apoderado[1])
    assert respuesta.status_code == 422
    assert respuesta.json()["codigo"] == "CATEGORIA_INCOMPATIBLE"


@pytest.fixture
def activar_franja() -> Iterator[Callable[[int], None]]:
    """Activa franjas como lo haría el panel y las deja como estaban (el catálogo es común)."""
    estaban_inactivas: list[int] = []

    def activar(franja_id: int) -> None:
        with SessionLocal() as db:
            if not db.scalar(text("SELECT activa FROM franjas WHERE id = :id"), {"id": franja_id}):
                estaban_inactivas.append(franja_id)
            db.execute(text("UPDATE franjas SET activa = true WHERE id = :id"), {"id": franja_id})
            db.commit()

    yield activar
    with SessionLocal() as db:
        db.execute(
            text("UPDATE franjas SET activa = false WHERE id = ANY(:ids)"),
            {"ids": estaban_inactivas},
        )
        db.commit()


def _filas_de_inscripcion() -> tuple[int, int, int]:
    with SessionLocal() as db:
        return tuple(  # type: ignore[return-value]
            db.scalar(text(f"SELECT count(*) FROM {tabla}"))
            for tabla in ("alumnos", "consentimientos", "inscripciones")
        )


def _como_titular(cuerpo: dict[str, Any]) -> dict[str, Any]:
    """El consentimiento de un adulto: lo acepta él mismo, con el texto de adultos."""
    cuerpo["consentimiento"] = {
        **cuerpo["consentimiento"],
        "parentesco": "titular",
        "version": consentimiento.VERSION_ADULTO,
    }
    return cuerpo


@pytest.mark.usefixtures("periodo")
def test_un_adulto_se_inscribe_como_titular_en_la_noche(
    client: TestClient, apoderado: tuple[int, dict[str, str]]
) -> None:
    franja = h.franja_id(categoria="Varones y damas mayores")
    assert franja in [f["id"] for f in client.get(f"{URL}/oferta").json()["franjas"]]
    adulto = {"fecha_nacimiento": "1995-05-10", "sexo": "M", "nombres": "José"}
    sugerencias = client.get(
        f"{URL}/oferta/sugerencias", params={"fecha_nacimiento": "1995-05-10", "sexo": "M"}
    ).json()
    assert [c["nombre"] for c in sugerencias["categorias"]] == ["Varones y damas mayores"]

    respuesta = client.post(
        URL, json=_como_titular(h.cuerpo(franja_id=franja, alumno=adulto)), headers=apoderado[1]
    )
    assert respuesta.status_code == 201, respuesta.json()
    assert respuesta.json()["categoria"] == "Varones y damas mayores"
    with SessionLocal() as db:
        parentesco = db.scalar(text("SELECT parentesco FROM consentimientos"))
    assert parentesco == "titular"


@pytest.mark.usefixtures("periodo")
def test_un_adulto_no_puede_tener_representante(
    client: TestClient, apoderado: tuple[int, dict[str, str]]
) -> None:
    franja = h.franja_id(categoria="Varones y damas mayores")
    cuerpo = h.cuerpo(franja_id=franja, alumno={"fecha_nacimiento": "2000-01-01", "sexo": "M"})
    respuesta = client.post(URL, json=cuerpo, headers=apoderado[1])  # parentesco "madre"
    assert respuesta.status_code == 422
    assert respuesta.json()["codigo"] == "CONSENTIMIENTO_NO_CORRESPONDE"
    assert _filas_de_inscripcion() == (0, 0, 0)  # se rechaza antes de crear nada


@pytest.mark.usefixtures("periodo")
def test_un_menor_no_puede_ser_titular(
    client: TestClient, apoderado: tuple[int, dict[str, str]]
) -> None:
    respuesta = client.post(URL, json=_como_titular(h.cuerpo()), headers=apoderado[1])
    assert respuesta.status_code == 422
    assert respuesta.json()["codigo"] == "CONSENTIMIENTO_NO_CORRESPONDE"


@pytest.mark.usefixtures("periodo")
def test_la_mayoria_de_edad_se_mide_a_la_fecha_de_corte(
    client: TestClient, apoderado: tuple[int, dict[str, str]]
) -> None:
    franja = h.franja_id(categoria="Señoritas 15–17")
    # Cumple 18 justo en la fecha de corte (01/03/2027): ya es mayor de edad, así que su
    # madre ya no puede aceptar por ella.
    cumple_18 = h.cuerpo(franja_id=franja, alumno={"fecha_nacimiento": "2009-03-01"})
    respuesta = client.post(URL, json=cumple_18, headers=apoderado[1])
    assert respuesta.status_code == 422
    assert respuesta.json()["codigo"] == "CONSENTIMIENTO_NO_CORRESPONDE"
    # Un día menos: tiene 17 años y se inscribe.
    tiene_17 = h.cuerpo(franja_id=franja, alumno={"fecha_nacimiento": "2009-03-02"})
    assert client.post(URL, json=tiene_17, headers=apoderado[1]).status_code == 201


@pytest.mark.usefixtures("periodo")
def test_plan_sin_precio(client: TestClient, apoderado: tuple[int, dict[str, str]]) -> None:
    respuesta = client.post(URL, json=h.cuerpo(plan="semestral"), headers=apoderado[1])
    assert respuesta.status_code == 422
    assert respuesta.json()["codigo"] == "PLAN_SIN_PRECIO"


def test_inscripciones_cerradas(
    client: TestClient, periodo: int, apoderado: tuple[int, dict[str, str]]
) -> None:
    with SessionLocal() as db:
        db.execute(text("UPDATE periodos SET inscripciones_abiertas = false"))
        db.commit()
    respuesta = client.post(URL, json=h.cuerpo(), headers=apoderado[1])
    assert respuesta.status_code == 409
    assert respuesta.json()["codigo"] == "INSCRIPCIONES_CERRADAS"


@pytest.mark.usefixtures("periodo")
def test_consentimiento_de_otra_version(
    client: TestClient, apoderado: tuple[int, dict[str, str]]
) -> None:
    cuerpo = h.cuerpo()
    cuerpo["consentimiento"]["version"] = "2026-01"
    respuesta = client.post(URL, json=cuerpo, headers=apoderado[1])
    assert respuesta.status_code == 422
    assert respuesta.json()["codigo"] == "CONSENTIMIENTO_DESACTUALIZADO"


@pytest.mark.usefixtures("periodo")
@pytest.mark.parametrize(
    "cambios",
    [
        {"alumno": {"dni": "1234567"}},
        {"alumno": {"nombres": "   "}},
        {"plan": "diario"},
        {
            "consentimiento": {
                "parentesco": "madre",
                "declara_representacion": False,
                "version": "2027-01",
            }
        },
    ],
)
def test_datos_invalidos(
    client: TestClient, apoderado: tuple[int, dict[str, str]], cambios: dict[str, Any]
) -> None:
    respuesta = client.post(URL, json=h.cuerpo(**cambios), headers=apoderado[1])
    assert respuesta.status_code == 422
    assert respuesta.json()["codigo"] == "DATOS_INVALIDOS"


# --- Roles --------------------------------------------------------------------------------


@pytest.mark.usefixtures("periodo")
def test_sin_sesion(client: TestClient) -> None:
    assert client.post(URL, json=h.cuerpo()).status_code == 401
    assert client.get(URL).status_code == 401


@pytest.mark.usefixtures("periodo")
@pytest.mark.parametrize("rol", [Rol.ADMIN, Rol.ENTRENADOR])
def test_rol_incorrecto(client: TestClient, rol: Rol) -> None:
    _, cabecera = h.usuario(rol)
    respuesta = client.post(URL, json=h.cuerpo(), headers=cabecera)
    assert respuesta.status_code == 403
    assert respuesta.json()["codigo"] == "NO_AUTORIZADO"


# --- Mis inscripciones --------------------------------------------------------------------


@pytest.mark.usefixtures("periodo")
def test_listar_y_ver_solo_las_propias(
    client: TestClient, apoderado: tuple[int, dict[str, str]]
) -> None:
    _, cabecera = apoderado
    creada = client.post(URL, json=h.cuerpo(), headers=cabecera).json()

    assert client.get(URL, headers=cabecera).json() == [creada]
    assert client.get(f"{URL}/{creada['id']}", headers=cabecera).json() == creada

    _, ajeno = h.usuario()
    assert client.get(URL, headers=ajeno).json() == []
    respuesta = client.get(f"{URL}/{creada['id']}", headers=ajeno)
    assert respuesta.status_code == 404  # no se revela que existe
    assert respuesta.json()["codigo"] == "NO_ENCONTRADO"
    assert client.get(f"{URL}/999999", headers=cabecera).status_code == 404


@pytest.mark.usefixtures("periodo")
def test_reserva_vencida_se_muestra_vencida(
    client: TestClient, apoderado: tuple[int, dict[str, str]]
) -> None:
    _, cabecera = apoderado
    creada = client.post(URL, json=h.cuerpo(), headers=cabecera).json()
    h.vencer(creada["id"])
    assert client.get(f"{URL}/{creada['id']}", headers=cabecera).json()["estado"] == "vencida"


# --- Concurrencia (RNF-02) ----------------------------------------------------------------


def test_concurrencia_20_inscripciones_por_el_ultimo_cupo(periodo: int) -> None:
    franja_id = h.franja_id()
    h.llenar(periodo, franja_id, CAPACIDAD_DIAS - 1, "pendiente_examen", dias="MJS")
    cabeceras = [h.usuario()[1] for _ in range(20)]
    app = create_app()
    barrera = threading.Barrier(len(cabeceras))
    resultados: list[tuple[int, str | None]] = []
    candado = threading.Lock()

    def inscribir(i: int) -> None:
        cuerpo = h.cuerpo(alumno={"dni": f"{80_000_000 + i}"}, franja_id=franja_id)
        with TestClient(app, base_url="https://testserver") as cliente:
            barrera.wait()
            respuesta = cliente.post(URL, json=cuerpo, headers=cabeceras[i])
        with candado:
            codigo = None if respuesta.status_code == 201 else respuesta.json()["codigo"]
            resultados.append((respuesta.status_code, codigo))

    hilos = [threading.Thread(target=inscribir, args=(i,)) for i in range(len(cabeceras))]
    for hilo in hilos:
        hilo.start()
    for hilo in hilos:
        hilo.join(timeout=60)

    assert sorted(resultados) == [(201, None)] + [(409, "CUPO_AGOTADO")] * 19
    with SessionLocal() as db:
        reservas = db.scalar(
            text("SELECT count(*) FROM inscripciones WHERE estado = 'pendiente_pago'")
        )
    assert reservas == 1


# --- Reglas puras -------------------------------------------------------------------------


def test_fecha_de_inicio() -> None:
    periodo = Periodo(fecha_inicio_clases=date(2027, 3, 1))
    assert fecha_de_inicio(periodo, date(2026, 12, 14)) == date(2027, 3, 1)
    # Ya empezaron las clases: el siguiente día de clase (lunes a sábado).
    assert fecha_de_inicio(periodo, date(2027, 4, 7)) == date(2027, 4, 8)  # miércoles → jueves
    assert fecha_de_inicio(periodo, date(2027, 4, 10)) == date(2027, 4, 12)  # sábado → lunes


def test_el_texto_del_consentimiento_es_el_del_frontend() -> None:
    archivo = (
        Path(__file__).resolve().parents[2]
        / "frontend/src/features/inscripciones/consentimiento.ts"
    )
    if not archivo.exists():  # p. ej., dentro de la imagen de Docker del backend
        pytest.skip("No está el frontend")
    fuente = archivo.read_text(encoding="utf-8")
    assert f"VERSION_CONSENTIMIENTO = '{consentimiento.VERSION_VIGENTE}'" in fuente
    texto_frontend = fuente.split("TEXTO_CONSENTIMIENTO = `", 1)[1].split("`", 1)[0]
    assert texto_frontend == consentimiento.TEXTOS[consentimiento.VERSION_VIGENTE]
    assert f"VERSION_CONSENTIMIENTO_ADULTO = '{consentimiento.VERSION_ADULTO}'" in fuente
    texto_adulto = fuente.split("TEXTO_CONSENTIMIENTO_ADULTO = `", 1)[1].split("`", 1)[0]
    assert texto_adulto == consentimiento.TEXTOS[consentimiento.VERSION_ADULTO]
