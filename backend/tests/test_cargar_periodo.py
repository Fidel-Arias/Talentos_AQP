import pytest
from sqlalchemy import select

from app.db.session import SessionLocal
from app.modules.inscripciones import cargar_periodo
from app.modules.inscripciones.models import Periodo


def test_crea_el_periodo_y_es_idempotente(capsys: pytest.CaptureFixture[str]) -> None:
    cargar_periodo.main([])
    cargar_periodo.main(["--inicio", "2027-04-01"])  # ya existe: no se modifica

    with SessionLocal() as db:
        periodos = list(db.scalars(select(Periodo)))
    assert len(periodos) == 1
    periodo = periodos[0]
    assert periodo.nombre == "2027"
    assert periodo.fecha_inicio_clases.isoformat() == "2027-01-04"  # clases de verano
    assert periodo.inscripciones_abiertas is True
    assert periodo.minutos_reserva == 2880  # 48 horas: el Yape se registra a mano (C-17)
    assert "ya existe" in capsys.readouterr().out


def test_fechas_invalidas_las_rechaza_la_base() -> None:
    with pytest.raises(Exception, match="ck_periodos_fechas"):
        cargar_periodo.main(["--nombre", "2028", "--inicio", "2028-03-01", "--fin", "2028-01-01"])
