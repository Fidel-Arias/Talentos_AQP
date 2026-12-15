"""API de oferta e inscripción con reserva de cupo (VG-8).

Usan el catálogo inicial de la migración de datos: en cada sede, cada franja de la
mañana tiene 2 horarios (LMV y MJS) con las canchas 1 y 2, es decir, 60 cupos.
"""

import secrets
import threading
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text

from app.db.session import SessionLocal
from app.main import create_app
from app.modules.auth.models import Rol, Usuario
from app.modules.auth.seguridad import emitir_access_token
from app.modules.inscripciones import consentimiento
from app.modules.inscripciones.models import Consentimiento, Inscripcion, Periodo
from app.modules.inscripciones.service import fecha_de_inicio

CAPACIDAD = 60
URL = "/api/v1/inscripciones"


# --- Ayudas -----------------------------------------------------------------------------


def _usuario(rol: Rol = Rol.APODERADO) -> tuple[int, dict[str, str]]:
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


def _franja_id(sede: str = "Don Bosco", categoria: str = "Señoritas 13–17") -> int:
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


def _llenar(periodo_id: int, franja_id: int, n: int, estado: str, minutos: int = 30) -> None:
    """Inserta ``n`` inscripciones de otros alumnos en la franja (``minutos`` < 0: vencidas)."""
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
                  reserva_expira_en, codigo_carnet)
                SELECT alumno_id, :periodo, :franja, id, 'mensual', 3000, 17000,
                  DATE '2027-03-01', CAST(:estado AS varchar),
                  now() + make_interval(mins => CAST(:minutos AS int)),
                  CASE WHEN CAST(:estado AS varchar) <> 'pendiente_pago'
                       THEN substr(md5(random()::text || alumno_id), 1, 22) END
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
            },
        )
        db.commit()


def _cuerpo(**cambios: Any) -> dict[str, Any]:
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
        "franja_id": _franja_id(),
        "plan": "mensual",
        "consentimiento": {
            "parentesco": "madre",
            "declara_representacion": True,
            "version": consentimiento.VERSION_VIGENTE,
        },
    }
    cuerpo.update(cambios)
    return cuerpo


def _vencer(inscripcion_id: int) -> None:
    with SessionLocal() as db:
        db.execute(
            text(
                "UPDATE inscripciones SET reserva_expira_en = now() - interval '1 minute'"
                " WHERE id = :id"
            ),
            {"id": inscripcion_id},
        )
        db.commit()


@pytest.fixture
def periodo() -> int:
    with SessionLocal() as db:
        nuevo = Periodo(
            nombre="2027",
            fecha_inicio_clases=date(2027, 3, 1),
            fecha_fin=date(2027, 12, 20),
            fecha_corte_edad=date(2027, 3, 1),
            minutos_reserva=30,
            inscripciones_abiertas=True,
        )
        db.add(nuevo)
        db.commit()
        return nuevo.id


@pytest.fixture
def apoderado() -> tuple[int, dict[str, str]]:
    return _usuario()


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
        "matricula": 3000,
        "mensual": 17000,
        "semestral": None,
        "anual": None,
    }
    assert [s["nombre"] for s in oferta["sedes"]] == ["Don Bosco", "Cayma"]
    senoritas = next(c for c in oferta["categorias"] if c["nombre"] == "Señoritas 13–17")
    assert (senoritas["edad_min"], senoritas["edad_max"], senoritas["sexo"]) == (13, 17, "F")
    assert [(n["nombre"], n["dias"]["codigo"]) for n in oferta["niveles"]] == [
        ("Básico", "MJS"),
        ("Intermedio", "MJS"),
        ("Avanzado", "LMV"),
    ]
    assert len(oferta["franjas"]) == 6
    franja = next(f for f in oferta["franjas"] if f["id"] == _franja_id())
    assert franja == {
        "id": franja["id"],
        "sede_id": oferta["sedes"][0]["id"],
        "categoria_id": senoritas["id"],
        "hora_inicio": "08:00",
        "hora_fin": "09:30",
        "turno": "manana",
        "cupos_libres": CAPACIDAD,
    }


def test_cupos_libres_descuentan_lo_ocupado_pero_no_las_reservas_vencidas(
    client: TestClient, periodo: int
) -> None:
    franja_id = _franja_id()
    _llenar(periodo, franja_id, 5, "pendiente_examen")
    _llenar(periodo, franja_id, 3, "pendiente_pago")  # reservas vigentes
    _llenar(periodo, franja_id, 4, "pendiente_pago", minutos=-1)  # vencidas: no ocupan
    _llenar(periodo, franja_id, 2, "vencida")

    franjas = client.get(f"{URL}/oferta").json()["franjas"]
    cupos = {f["id"]: f["cupos_libres"] for f in franjas}
    assert cupos[franja_id] == CAPACIDAD - 8
    assert cupos[_franja_id(sede="Cayma")] == CAPACIDAD


def test_oferta_sin_periodo(client: TestClient) -> None:
    respuesta = client.get(f"{URL}/oferta")
    assert respuesta.status_code == 404
    assert respuesta.json()["codigo"] == "NO_ENCONTRADO"


# --- Sugerencias --------------------------------------------------------------------------


@pytest.mark.usefixtures("periodo")
@pytest.mark.parametrize(
    ("fecha_nacimiento", "sexo", "edad", "categoria"),
    [
        ("2014-01-10", "F", 13, "Señoritas 13–17"),
        ("2014-01-10", "M", 13, None),  # en 13–17 solo hay señoritas
        ("2010-03-01", "F", 17, "Señoritas 13–17"),  # cumple 17 justo en la fecha de corte
        ("2010-03-02", "F", 16, "Señoritas 13–17"),
        ("2019-06-01", "M", 7, "Niños 5–9"),
        ("2016-02-28", "F", 11, "Niños 10–12"),
        ("2023-01-01", "F", 4, None),
    ],
)
def test_sugerencia_por_edad_y_sexo(
    client: TestClient, fecha_nacimiento: str, sexo: str, edad: int, categoria: str | None
) -> None:
    respuesta = client.get(
        f"{URL}/oferta/sugerencias", params={"fecha_nacimiento": fecha_nacimiento, "sexo": sexo}
    )
    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert datos["edad"] == edad
    if categoria is None:
        assert datos["categoria"] is None
        assert datos["franjas"] == []
    else:
        assert datos["categoria"]["nombre"] == categoria
        assert len(datos["franjas"]) == 2  # una por sede
        assert {f["categoria_id"] for f in datos["franjas"]} == {datos["categoria"]["id"]}


def test_sugerencias_omiten_franjas_sin_cupo(client: TestClient, periodo: int) -> None:
    _llenar(periodo, _franja_id(), CAPACIDAD, "pendiente_examen")
    datos = client.get(
        f"{URL}/oferta/sugerencias", params={"fecha_nacimiento": "2014-01-10", "sexo": "F"}
    ).json()
    assert [f["id"] for f in datos["franjas"]] == [_franja_id(sede="Cayma")]


# --- Crear inscripción --------------------------------------------------------------------


@pytest.mark.usefixtures("periodo")
def test_inscripcion_correcta(client: TestClient, apoderado: tuple[int, dict[str, str]]) -> None:
    _, cabecera = apoderado
    respuesta = client.post(URL, json=_cuerpo(), headers=cabecera)

    assert respuesta.status_code == 201, respuesta.json()
    datos = respuesta.json()
    expira = datetime.fromisoformat(datos.pop("reserva_expira_en"))
    assert timedelta(minutes=29) < expira - datetime.now(UTC) <= timedelta(minutes=30)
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
        "nivel": None,
        "dias": None,
        "monto_matricula_centimos": 3000,
        "monto_plan_centimos": 17000,
        "monto_total_centimos": 20000,
        "fecha_inicio": "2027-03-01",
        "motivo_anulacion": None,
    }

    # El cupo queda reservado y el consentimiento guarda la huella del texto aceptado.
    cupos = {f["id"]: f["cupos_libres"] for f in client.get(f"{URL}/oferta").json()["franjas"]}
    assert cupos[_franja_id()] == CAPACIDAD - 1
    with SessionLocal() as db:
        registro = db.scalars(select(Consentimiento)).one()
    assert registro.version == consentimiento.VERSION_VIGENTE
    assert registro.texto_sha256 == consentimiento.huella(consentimiento.VERSION_VIGENTE)


def test_cupo_agotado(
    client: TestClient, periodo: int, apoderado: tuple[int, dict[str, str]]
) -> None:
    _llenar(periodo, _franja_id(), CAPACIDAD - 10, "pendiente_examen")
    _llenar(periodo, _franja_id(), 10, "pendiente_pago")
    respuesta = client.post(URL, json=_cuerpo(), headers=apoderado[1])
    assert respuesta.status_code == 409
    assert respuesta.json() == {
        "codigo": "CUPO_AGOTADO",
        "mensaje": "La franja ya no tiene cupos disponibles.",
    }


def test_las_reservas_vencidas_no_ocupan_cupo(
    client: TestClient, periodo: int, apoderado: tuple[int, dict[str, str]]
) -> None:
    _llenar(periodo, _franja_id(), CAPACIDAD - 1, "pendiente_examen")
    _llenar(periodo, _franja_id(), 5, "pendiente_pago", minutos=-1)
    respuesta = client.post(URL, json=_cuerpo(), headers=apoderado[1])
    assert respuesta.status_code == 201


@pytest.mark.usefixtures("periodo")
def test_matricula_duplicada(client: TestClient, apoderado: tuple[int, dict[str, str]]) -> None:
    _, cabecera = apoderado
    assert client.post(URL, json=_cuerpo(), headers=cabecera).status_code == 201

    # Aunque elija otra franja compatible, ya tiene una inscripción activa en el periodo.
    otra = _cuerpo(franja_id=_franja_id(sede="Cayma"))
    respuesta = client.post(URL, json=otra, headers=cabecera)
    assert respuesta.status_code == 409
    assert respuesta.json()["codigo"] == "MATRICULA_DUPLICADA"


@pytest.mark.usefixtures("periodo")
def test_reserva_vencida_permite_reintentar_con_el_mismo_alumno(
    client: TestClient, apoderado: tuple[int, dict[str, str]]
) -> None:
    _, cabecera = apoderado
    primera = client.post(URL, json=_cuerpo(), headers=cabecera).json()
    _vencer(primera["id"])

    segunda = client.post(URL, json=_cuerpo(alumno={"nombres": "Ana"}), headers=cabecera)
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
    assert client.post(URL, json=_cuerpo(), headers=apoderado[1]).status_code == 201

    _, otro = _usuario()
    respuesta = client.post(URL, json=_cuerpo(), headers=otro)
    assert respuesta.status_code == 409
    assert respuesta.json()["codigo"] == "ALUMNO_YA_REGISTRADO"
    assert "DNI" in respuesta.json()["mensaje"]


@pytest.mark.usefixtures("periodo")
def test_categoria_incompatible(client: TestClient, apoderado: tuple[int, dict[str, str]]) -> None:
    # Un varón de 13 años no entra en Señoritas 13–17.
    respuesta = client.post(URL, json=_cuerpo(alumno={"sexo": "M"}), headers=apoderado[1])
    assert respuesta.status_code == 422
    assert respuesta.json()["codigo"] == "CATEGORIA_INCOMPATIBLE"


@pytest.mark.usefixtures("periodo")
def test_plan_sin_precio(client: TestClient, apoderado: tuple[int, dict[str, str]]) -> None:
    respuesta = client.post(URL, json=_cuerpo(plan="semestral"), headers=apoderado[1])
    assert respuesta.status_code == 422
    assert respuesta.json()["codigo"] == "PLAN_SIN_PRECIO"


def test_inscripciones_cerradas(
    client: TestClient, periodo: int, apoderado: tuple[int, dict[str, str]]
) -> None:
    with SessionLocal() as db:
        db.execute(text("UPDATE periodos SET inscripciones_abiertas = false"))
        db.commit()
    respuesta = client.post(URL, json=_cuerpo(), headers=apoderado[1])
    assert respuesta.status_code == 409
    assert respuesta.json()["codigo"] == "INSCRIPCIONES_CERRADAS"


@pytest.mark.usefixtures("periodo")
def test_consentimiento_de_otra_version(
    client: TestClient, apoderado: tuple[int, dict[str, str]]
) -> None:
    cuerpo = _cuerpo()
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
    respuesta = client.post(URL, json=_cuerpo(**cambios), headers=apoderado[1])
    assert respuesta.status_code == 422
    assert respuesta.json()["codigo"] == "DATOS_INVALIDOS"


# --- Roles --------------------------------------------------------------------------------


@pytest.mark.usefixtures("periodo")
def test_sin_sesion(client: TestClient) -> None:
    assert client.post(URL, json=_cuerpo()).status_code == 401
    assert client.get(URL).status_code == 401


@pytest.mark.usefixtures("periodo")
@pytest.mark.parametrize("rol", [Rol.ADMIN, Rol.ENTRENADOR])
def test_rol_incorrecto(client: TestClient, rol: Rol) -> None:
    _, cabecera = _usuario(rol)
    respuesta = client.post(URL, json=_cuerpo(), headers=cabecera)
    assert respuesta.status_code == 403
    assert respuesta.json()["codigo"] == "NO_AUTORIZADO"


# --- Mis inscripciones --------------------------------------------------------------------


@pytest.mark.usefixtures("periodo")
def test_listar_y_ver_solo_las_propias(
    client: TestClient, apoderado: tuple[int, dict[str, str]]
) -> None:
    _, cabecera = apoderado
    creada = client.post(URL, json=_cuerpo(), headers=cabecera).json()

    assert client.get(URL, headers=cabecera).json() == [creada]
    assert client.get(f"{URL}/{creada['id']}", headers=cabecera).json() == creada

    _, ajeno = _usuario()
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
    creada = client.post(URL, json=_cuerpo(), headers=cabecera).json()
    _vencer(creada["id"])
    assert client.get(f"{URL}/{creada['id']}", headers=cabecera).json()["estado"] == "vencida"


# --- Concurrencia (RNF-02) ----------------------------------------------------------------


def test_concurrencia_20_inscripciones_por_el_ultimo_cupo(periodo: int) -> None:
    franja_id = _franja_id()
    _llenar(periodo, franja_id, CAPACIDAD - 1, "pendiente_examen")
    cabeceras = [_usuario()[1] for _ in range(20)]
    app = create_app()
    barrera = threading.Barrier(len(cabeceras))
    resultados: list[tuple[int, str | None]] = []
    candado = threading.Lock()

    def inscribir(i: int) -> None:
        cuerpo = _cuerpo(alumno={"dni": f"{80_000_000 + i}"}, franja_id=franja_id)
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
