"""Contacto de la academia y qué formas de pago ofrece el sitio (público, sin sesión)."""

import logging

import pytest
from ayudas import URL
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings

NUMERO = "51900000000"


@pytest.mark.parametrize(
    ("crudo", "esperado"),
    [
        ("51900000000", NUMERO),
        ("+51 900 000 000", NUMERO),
        ("(51) 900-000-000", NUMERO),
        (" 51900000000 ", NUMERO),
        ("1234567890", "1234567890"),  # 10 dígitos: el mínimo
        ("123456789012345", "123456789012345"),  # 15 dígitos: el máximo
    ],
)
def test_contacto_whatsapp_se_normaliza(crudo: str, esperado: str) -> None:
    assert Settings(contacto_whatsapp=crudo).contacto_whatsapp == esperado


@pytest.mark.parametrize("crudo", [None, "", "   ", "+()-"])
def test_contacto_whatsapp_vacio_es_none(crudo: str | None) -> None:
    assert Settings(contacto_whatsapp=crudo).contacto_whatsapp is None


@pytest.mark.parametrize("crudo", ["123456789", "1234567890123456", "abc51900000000", "51 9x0"])
def test_contacto_whatsapp_invalido_es_none_y_avisa_sin_el_valor(
    crudo: str, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Las migraciones de la sesión de pruebas (fileConfig de Alembic) desactivan los loggers
    # ya creados.
    monkeypatch.setattr(logging.getLogger("app.core.config"), "disabled", False)
    with caplog.at_level(logging.WARNING):
        ajustes = Settings(contacto_whatsapp=crudo)

    assert ajustes.contacto_whatsapp is None
    assert "CONTACTO_WHATSAPP" in caplog.text
    assert crudo.strip() not in caplog.text


def test_contacto_whatsapp_se_lee_del_entorno(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CONTACTO_WHATSAPP", "+51 900 000 000")
    assert Settings().contacto_whatsapp == NUMERO


def test_el_sitio_es_publico_y_sin_configurar_no_ofrece_nada(client: TestClient) -> None:
    respuesta = client.get(f"{URL}/sitio")

    assert respuesta.status_code == 200
    assert respuesta.json() == {"whatsapp": None, "pago_en_linea": False, "pago_manual": False}


def test_el_sitio_con_todo_configurado(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    ajustes = get_settings()
    monkeypatch.setattr(ajustes, "contacto_whatsapp", NUMERO)
    monkeypatch.setattr(ajustes, "mp_access_token", "tok-secreto")
    monkeypatch.setattr(ajustes, "mp_webhook_secret", "sec-secreto")
    monkeypatch.setattr(ajustes, "pago_yape", "900000001")

    respuesta = client.get(f"{URL}/sitio")

    assert respuesta.json() == {"whatsapp": NUMERO, "pago_en_linea": True, "pago_manual": True}


@pytest.mark.parametrize("campo", ["pago_yape", "pago_cuenta", "pago_cci"])
def test_pago_manual_basta_con_yape_cuenta_o_cci(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, campo: str
) -> None:
    monkeypatch.setattr(get_settings(), campo, "123")
    assert client.get(f"{URL}/sitio").json()["pago_manual"] is True


def test_titular_o_banco_solos_no_son_pago_manual(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "pago_titular", "Academia")
    monkeypatch.setattr(get_settings(), "pago_banco", "BCP")
    assert client.get(f"{URL}/sitio").json()["pago_manual"] is False


def test_el_sitio_no_expone_datos_de_pago_ni_secretos(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    ajustes = get_settings()
    for campo, valor in {
        "pago_titular": "Titular Reservado",
        "pago_yape": "900000001",
        "pago_cuenta": "11112222",
        "pago_cci": "33334444",
        "mp_access_token": "tok-secreto",
        "mp_webhook_secret": "sec-secreto",
    }.items():
        monkeypatch.setattr(ajustes, campo, valor)

    respuesta = client.get(f"{URL}/sitio")

    assert set(respuesta.json()) == {"whatsapp", "pago_en_linea", "pago_manual"}
    for valor in ("Titular Reservado", "900000001", "11112222", "33334444", "secreto"):
        assert valor not in respuesta.text
