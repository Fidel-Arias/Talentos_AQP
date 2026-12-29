"""Reglas que impone la base de datos (diseño de datos v0.2, §4.2) y catálogo inicial (§8.1).

Cada prueba corre en una transacción que se deshace al final (fixture ``db``).
"""

import secrets
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

import pytest
from sqlalchemy import func, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.auth.models import Rol, Usuario
from app.modules.inscripciones import repository
from app.modules.inscripciones.models import (
    Alumno,
    Cancha,
    Categoria,
    Consentimiento,
    Franja,
    Horario,
    HorarioCancha,
    Inscripcion,
    Nivel,
    Pago,
    Periodo,
    Sede,
    Tarifa,
)
from app.modules.inscripciones.models.enums import (
    Concepto,
    EstadoInscripcion,
    EstadoPago,
    MedioPago,
    Parentesco,
    Plan,
    Sexo,
)


def _usuario(db: Session, rol: Rol = Rol.APODERADO) -> Usuario:
    usuario = Usuario(
        email=f"{secrets.token_hex(4)}@ejemplo.pe",
        password_hash="x",
        nombres="María",
        apellidos="Pérez",
        rol=rol,
    )
    db.add(usuario)
    db.flush()
    return usuario


def _periodo(db: Session) -> Periodo:
    periodo = Periodo(
        nombre="2027",
        fecha_inicio_clases=date(2027, 3, 1),
        fecha_fin=date(2027, 12, 20),
        fecha_corte_edad=date(2027, 3, 1),
    )
    db.add(periodo)
    db.flush()
    return periodo


def _alumno(db: Session, apoderado: Usuario, dni: str = "71234512") -> Alumno:
    alumno = Alumno(
        apoderado_id=apoderado.id,
        nombres="Ana",
        apellidos="Pérez",
        dni=dni,
        fecha_nacimiento=date(2013, 5, 10),
        sexo=Sexo.FEMENINO,
    )
    db.add(alumno)
    db.flush()
    return alumno


def _franja(db: Session, sede: str = "Don Bosco") -> Franja:
    return db.scalars(
        select(Franja)
        .join(Sede, Sede.id == Franja.sede_id)
        .join(Categoria, Categoria.id == Franja.categoria_id)
        .where(Sede.nombre == sede, Categoria.nombre == "Señoritas 13–17")
    ).one()


def _inscripcion(db: Session, **cambios: Any) -> Inscripcion:
    """Inscripción válida en ``pendiente_pago``; ``cambios`` sobrescribe campos."""
    apoderado = cambios.pop("apoderado", None) or _usuario(db)
    alumno = cambios.pop("alumno", None) or _alumno(db, apoderado)
    periodo = cambios.pop("periodo", None) or _periodo(db)
    consentimiento = Consentimiento(
        apoderado_id=apoderado.id,
        alumno_id=alumno.id,
        parentesco=Parentesco.MADRE,
        declara_representacion=True,
        version="1.0",
        texto_sha256="a" * 64,
    )
    db.add(consentimiento)
    db.flush()
    valores: dict[str, Any] = {
        "alumno_id": alumno.id,
        "periodo_id": periodo.id,
        "franja_id": _franja(db).id,
        "consentimiento_id": consentimiento.id,
        "plan": Plan.MENSUAL,
        "monto_matricula_centimos": 3000,
        "monto_plan_centimos": 17000,
        "fecha_inicio": date(2027, 3, 1),
        "estado": EstadoInscripcion.PENDIENTE_PAGO,
        "reserva_expira_en": datetime.now(UTC) + timedelta(minutes=30),
    }
    valores.update(cambios)
    inscripcion = Inscripcion(**valores)
    db.add(inscripcion)
    db.flush()
    return inscripcion


def _codigo() -> str:
    return secrets.token_urlsafe(16)


# --- Catálogo inicial (§8.1) ------------------------------------------------------


def test_catalogo_inicial(db: Session) -> None:
    assert set(db.scalars(select(Sede.nombre))) == {"Don Bosco", "Cayma"}
    assert db.scalar(select(func.count()).select_from(Cancha)) == 6
    # Mañana: 3 franjas x 2 sedes. Tarde: 3 en Don Bosco. Noche: 1 en Don Bosco.
    assert db.scalar(select(func.count()).select_from(Franja)) == 10
    assert db.scalar(select(func.count()).select_from(Horario)) == 20  # 2 por franja (LMV, MJS)
    assert list(db.scalars(select(Nivel.nombre).order_by(Nivel.orden))) == [
        "Básico",
        "Intermedio",
        "Avanzado",
    ]


def test_categorias_iniciales_con_edades_y_sexo(db: Session) -> None:
    filas = db.execute(
        select(
            Categoria.nombre,
            Categoria.edad_min,
            Categoria.edad_max,
            Categoria.sexo,
            Categoria.edad_min_femenino,
        )
    )
    assert {tuple(fila) for fila in filas} == {
        ("Niños 6–9", 6, 9, None, None),
        ("Niños 10–12", 10, 12, None, None),
        ("Niños 6–11", 6, 11, None, None),
        ("Señoritas 13–17", 13, 17, "F", None),
        ("Señoritas 12–14", 12, 14, "F", None),
        ("Señoritas 15–17", 15, 17, "F", None),
        # VG-38: varones de toda edad (desde la menor edad mínima) y damas desde 18.
        ("Varones y damas mayores", 6, 99, None, 18),
    }


def test_franjas_iniciales_con_sus_horas(db: Session) -> None:
    filas = db.execute(
        select(Sede.nombre, Categoria.nombre, Franja.hora_inicio, Franja.hora_fin)
        .join(Sede, Sede.id == Franja.sede_id)
        .join(Categoria, Categoria.id == Franja.categoria_id)
    )
    manana = [
        ("Señoritas 13–17", time(8), time(9, 30)),
        ("Niños 6–9", time(9, 30), time(11)),
        ("Niños 10–12", time(11), time(12, 30)),
    ]
    don_bosco = [
        ("Niños 6–11", time(13, 30), time(15)),
        ("Señoritas 12–14", time(15), time(16, 30)),
        ("Señoritas 15–17", time(16, 30), time(18)),
        ("Varones y damas mayores", time(18), time(19, 30)),
    ]
    esperado = {("Don Bosco", *f) for f in manana + don_bosco} | {("Cayma", *f) for f in manana}
    assert {tuple(fila) for fila in filas} == esperado


def test_todas_las_franjas_activas_tambien_varones_18(db: Session) -> None:
    # Los adultos se inscriben como titulares (migración d5f2a7c9e831).
    filas = db.execute(
        select(Categoria.nombre, Franja.activa).join(Categoria, Categoria.id == Franja.categoria_id)
    ).all()
    assert all(activa for _, activa in filas)
    assert len(filas) == 10


def test_cupos_por_horario_30_en_la_manana_y_60_en_la_tarde_y_noche(db: Session) -> None:
    filas = db.execute(
        select(Franja.hora_inicio, Sede.nombre, func.sum(Cancha.capacidad))
        .select_from(HorarioCancha)
        .join(Cancha, Cancha.id == HorarioCancha.cancha_id)
        .join(Horario, Horario.id == HorarioCancha.horario_id)
        .join(Franja, Franja.id == Horario.franja_id)
        .join(Sede, Sede.id == Franja.sede_id)
        .group_by(Horario.id, Franja.hora_inicio, Sede.nombre)
    ).all()
    assert len(filas) == 20
    for hora_inicio, _sede, cupos in filas:
        assert cupos == (30 if hora_inicio < time(12) else 60)


def test_capacidad_360_en_la_manana_360_en_la_tarde_y_120_en_la_noche(db: Session) -> None:
    def capacidad(desde: time, hasta: time) -> int | None:
        return db.scalar(
            select(func.sum(Cancha.capacidad))
            .select_from(HorarioCancha)
            .join(Cancha, Cancha.id == HorarioCancha.cancha_id)
            .join(Horario, Horario.id == HorarioCancha.horario_id)
            .join(Franja, Franja.id == Horario.franja_id)
            .where(Franja.hora_inicio >= desde, Franja.hora_inicio < hasta)
        )

    # Mañana: 6 franjas x 2 horarios x 30. Tarde: 3 x 2 x 60. Noche: 1 x 2 x 60.
    assert capacidad(time(0), time(12)) == 360
    assert capacidad(time(12), time(18)) == 360
    assert capacidad(time(18), time(23, 59)) == 120


def test_el_catalogo_no_pone_una_cancha_en_dos_franjas_a_la_vez(db: Session) -> None:
    filas = db.execute(
        select(
            Franja.id,
            Horario.grupo_dias_id,
            HorarioCancha.cancha_id,
            Franja.hora_inicio,
            Franja.hora_fin,
        )
        .join(Horario, Horario.franja_id == Franja.id)
        .join(HorarioCancha, HorarioCancha.horario_id == Horario.id)
    ).all()
    assert len(filas) > 0
    # Comprobación aparte de la consulta del panel, también con las franjas inactivas
    # (para que activar Varones 18+ no cree choques): se cruzan si cada una empieza antes de
    # que termine la otra; terminar y empezar a la misma hora no es cruzarse.
    cruces = [
        (a, b)
        for i, a in enumerate(filas)
        for b in filas[i + 1 :]
        if a.id != b.id
        and a.grupo_dias_id == b.grupo_dias_id
        and a.cancha_id == b.cancha_id
        and a.hora_inicio < b.hora_fin
        and b.hora_inicio < a.hora_fin
    ]
    assert cruces == []
    # Lo mismo con la consulta que usa el panel.
    for franja_id in db.scalars(select(Franja.id)):
        assert repository.choque_de_cancha(db, franja_id) is None


def test_canchas_del_horario_son_de_su_sede(db: Session) -> None:
    distintas = db.scalar(
        select(func.count())
        .select_from(HorarioCancha)
        .join(Horario, Horario.id == HorarioCancha.horario_id)
        .join(Franja, Franja.id == Horario.franja_id)
        .join(Cancha, Cancha.id == HorarioCancha.cancha_id)
        .where(Cancha.sede_id != Franja.sede_id)
    )
    assert distintas == 0


def test_tarifas_iniciales(db: Session) -> None:
    filas = db.execute(
        select(Tarifa.concepto, Tarifa.monto_centimos).where(Tarifa.vigente_hasta.is_(None))
    )
    assert {concepto: monto for concepto, monto in filas} == {
        Concepto.MATRICULA: 3500,
        Concepto.MENSUAL: 17500,
        Concepto.UNIFORME: 9000,
    }


def test_tarifas_del_mismo_concepto_no_se_superponen(db: Session) -> None:
    with pytest.raises(IntegrityError, match="ex_tarifas_vigencia"), db.begin_nested():
        db.add(
            Tarifa(concepto=Concepto.MATRICULA, monto_centimos=3500, vigente_desde=date(2027, 1, 1))
        )
        db.flush()

    # Cerrando la vigente, la nueva sí entra.
    db.execute(
        update(Tarifa)
        .where(Tarifa.concepto == Concepto.MATRICULA, Tarifa.vigente_hasta.is_(None))
        .values(vigente_hasta=date(2026, 12, 31))
    )
    db.add(Tarifa(concepto=Concepto.MATRICULA, monto_centimos=3500, vigente_desde=date(2027, 1, 1)))
    db.flush()


# --- Alumnos y consentimientos ------------------------------------------------------


def test_dni_de_8_digitos(db: Session) -> None:
    apoderado = _usuario(db)
    with pytest.raises(IntegrityError, match="ck_alumnos_dni"), db.begin_nested():
        _alumno(db, apoderado, dni="1234567X")


def test_datos_personales_obligatorios_salvo_anonimizado(db: Session) -> None:
    apoderado = _usuario(db)
    with pytest.raises(IntegrityError, match="ck_alumnos_datos_personales"), db.begin_nested():
        db.add(Alumno(apoderado_id=apoderado.id, sexo=Sexo.FEMENINO))
        db.flush()

    db.add(Alumno(apoderado_id=apoderado.id, sexo=Sexo.FEMENINO, anonimizado_en=datetime.now(UTC)))
    db.flush()


def test_consentimiento_exige_declarar_representacion(db: Session) -> None:
    apoderado = _usuario(db)
    alumno = _alumno(db, apoderado)
    with pytest.raises(IntegrityError, match="declara_representacion"), db.begin_nested():
        db.add(
            Consentimiento(
                apoderado_id=apoderado.id,
                alumno_id=alumno.id,
                parentesco=Parentesco.PADRE,
                declara_representacion=False,
                version="1.0",
                texto_sha256="a" * 64,
            )
        )
        db.flush()


# --- Inscripciones ------------------------------------------------------------------


def test_matricula_unica_por_alumno_y_periodo(db: Session) -> None:
    primera = _inscripcion(db)
    alumno = db.get_one(Alumno, primera.alumno_id)
    apoderado = db.get_one(Usuario, alumno.apoderado_id)
    periodo = db.get_one(Periodo, primera.periodo_id)

    with pytest.raises(IntegrityError, match="ux_inscripcion_activa"), db.begin_nested():
        _inscripcion(db, apoderado=apoderado, alumno=alumno, periodo=periodo)

    # Una reserva vencida no bloquea el reintento.
    primera.estado = EstadoInscripcion.VENCIDA
    db.flush()
    _inscripcion(db, apoderado=apoderado, alumno=alumno, periodo=periodo)


def test_horario_debe_ser_de_la_franja_reservada(db: Session) -> None:
    otra_franja = _franja(db, sede="Cayma")
    horario_ajeno = db.scalars(select(Horario).where(Horario.franja_id == otra_franja.id)).first()
    assert horario_ajeno is not None
    with pytest.raises(IntegrityError, match="fk_inscripciones_horario_franja"), db.begin_nested():
        _inscripcion(db, horario_id=horario_ajeno.id)


def test_matriculada_requiere_horario_y_nivel(db: Session) -> None:
    with pytest.raises(IntegrityError, match="ck_inscripciones_matriculada"), db.begin_nested():
        _inscripcion(db, estado=EstadoInscripcion.MATRICULADA, codigo_carnet=_codigo())


def test_pagada_requiere_codigo(db: Session) -> None:
    def _matriculada_valida() -> dict[str, Any]:
        franja = _franja(db)
        horario = db.scalars(select(Horario).where(Horario.franja_id == franja.id)).first()
        nivel = db.scalars(select(Nivel)).first()
        return {"horario_id": horario.id, "nivel_id": nivel.id}

    with pytest.raises(IntegrityError, match="ck_inscripciones_carnet"), db.begin_nested():
        _inscripcion(db, estado=EstadoInscripcion.MATRICULADA, **_matriculada_valida())

    _inscripcion(
        db, estado=EstadoInscripcion.MATRICULADA, codigo_carnet=_codigo(), **_matriculada_valida()
    )


def test_anulada_requiere_motivo(db: Session) -> None:
    with pytest.raises(IntegrityError, match="ck_inscripciones_anulada"), db.begin_nested():
        _inscripcion(db, estado=EstadoInscripcion.ANULADA, motivo_anulacion="   ")


def test_renovacion_requiere_nivel(db: Session) -> None:
    with pytest.raises(IntegrityError, match="ck_inscripciones_renovacion"), db.begin_nested():
        _inscripcion(db, es_renovacion=True)


def test_actualizado_en_lo_mantiene_el_trigger(db: Session) -> None:
    inscripcion = _inscripcion(db)
    # Aunque se intente fijar un valor viejo, el trigger pone now().
    db.execute(
        text("UPDATE inscripciones SET actualizado_en = '2000-01-01' WHERE id = :id"),
        {"id": inscripcion.id},
    )
    db.refresh(inscripcion)
    assert inscripcion.actualizado_en.year > 2000


# --- Pagos --------------------------------------------------------------------------


def _pago(db: Session, inscripcion: Inscripcion, **cambios: Any) -> Pago:
    valores: dict[str, Any] = {
        "inscripcion_id": inscripcion.id,
        "medio": MedioPago.YAPE_PASARELA,
        "monto_centimos": 20000,
        "estado": EstadoPago.PENDIENTE,
    }
    valores.update(cambios)
    pago = Pago(**valores)
    db.add(pago)
    db.flush()
    return pago


def test_un_solo_pago_aprobado_por_inscripcion(db: Session) -> None:
    inscripcion = _inscripcion(db)
    _pago(db, inscripcion, estado=EstadoPago.APROBADO, mp_payment_id="111")
    with pytest.raises(IntegrityError, match="ux_pagos_aprobado"), db.begin_nested():
        _pago(db, inscripcion, estado=EstadoPago.APROBADO, mp_payment_id="222")


def test_un_solo_pago_pendiente_por_inscripcion(db: Session) -> None:
    """Un doble clic en "Pagar" no crea dos pagos pendientes (ux_pagos_pendiente)."""
    inscripcion = _inscripcion(db)
    primero = _pago(db, inscripcion)
    with pytest.raises(IntegrityError, match="ux_pagos_pendiente"), db.begin_nested():
        _pago(db, inscripcion)

    # Si el primero se rechaza, se puede reintentar con un pago nuevo.
    primero.estado = EstadoPago.RECHAZADO
    db.flush()
    _pago(db, inscripcion)


def test_pago_de_pasarela_aprobado_requiere_id_de_mercado_pago(db: Session) -> None:
    inscripcion = _inscripcion(db)
    with pytest.raises(IntegrityError, match="ck_pagos_pasarela"), db.begin_nested():
        _pago(db, inscripcion, estado=EstadoPago.APROBADO)


def test_pago_manual_requiere_voucher(db: Session) -> None:
    inscripcion = _inscripcion(db)
    with pytest.raises(IntegrityError, match="ck_pagos_manual"), db.begin_nested():
        _pago(db, inscripcion, medio=MedioPago.TRANSFERENCIA, estado=EstadoPago.APROBADO)


def test_numero_de_operacion_unico_por_medio(db: Session) -> None:
    admin = _usuario(db, Rol.ADMIN)
    voucher = {
        "numero_operacion": "12345678",
        "fecha_operacion": date(2027, 2, 20),
        "registrado_por": admin.id,
    }
    primera = _inscripcion(db)
    _pago(db, primera, medio=MedioPago.YAPE_DIRECTO, estado=EstadoPago.APROBADO, **voucher)

    segunda = _inscripcion(
        db,
        alumno=_alumno(db, admin, dni="70000001"),
        periodo=db.get_one(Periodo, primera.periodo_id),
    )
    with pytest.raises(IntegrityError, match="ux_pagos_operacion"), db.begin_nested():
        _pago(db, segunda, medio=MedioPago.YAPE_DIRECTO, estado=EstadoPago.APROBADO, **voucher)

    # El mismo número en otro medio (una transferencia bancaria) es otro voucher.
    _pago(db, segunda, medio=MedioPago.TRANSFERENCIA, estado=EstadoPago.APROBADO, **voucher)


def test_idempotency_key_la_genera_la_base(db: Session) -> None:
    pago = _pago(db, _inscripcion(db))
    db.refresh(pago)
    assert pago.idempotency_key is not None
