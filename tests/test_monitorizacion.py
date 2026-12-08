import configparser
import json

import pytest

from albaranes.monitorizacion import OCULTO, iniciar_sentry, limpiar_evento


def _cfg(dsn: str) -> configparser.ConfigParser:
    cfg = configparser.ConfigParser()
    cfg.read_dict({"sentry": {"dsn": dsn}})
    return cfg


def test_limpiar_evento_quita_datos_de_clientes():
    marco = {"filename": "main.py", "lineno": 10, "vars": {"cliente": "Nombre cliente"}}
    evento = {
        "exception": {"values": [{"type": "ValueError", "value": "Albarán XXXX de Nombre cliente", "stacktrace": {"frames": [marco]}}]},
        "threads": {"values": [{"stacktrace": {"frames": [dict(marco)]}}]},
        "logentry": {"message": "No se pudo deshacer: %s", "params": ["Nombre cliente"], "formatted": "… Nombre cliente"},
        "message": "Nombre cliente",
        "breadcrumbs": {"values": [{"message": "Albarán XXXX"}]},
        "extra": {"nota": "Nombre cliente"},
        "user": {"ip_address": "1.2.3.4"},
    }
    limpio = limpiar_evento(evento)
    texto = json.dumps(limpio, ensure_ascii=False)
    assert "Nombre cliente" not in texto and "XXXX" not in texto
    excepcion = limpio["exception"]["values"][0]
    assert excepcion["type"] == "ValueError" and excepcion["value"] == OCULTO
    assert excepcion["stacktrace"]["frames"][0]["lineno"] == 10
    assert limpio["logentry"] == {"message": "No se pudo deshacer: %s"}


def test_limpiar_evento_tolera_eventos_minimos():
    assert limpiar_evento({}) == {}


def test_sin_dsn_no_se_activa():
    assert iniciar_sentry(_cfg("  ")) is False
    assert iniciar_sentry(configparser.ConfigParser()) is False


def test_con_dsn_se_activa_sin_variables_ni_breadcrumbs(monkeypatch):
    sentry_sdk = pytest.importorskip("sentry_sdk")
    llamadas = []
    monkeypatch.setattr(sentry_sdk, "init", lambda **kw: llamadas.append(kw))
    assert iniciar_sentry(_cfg("https://clave@o1.ingest.sentry.io/1")) is True
    opciones = llamadas[0]
    assert opciones["max_breadcrumbs"] == 0
    assert opciones["data_collection"]["stack_frame_variables"] is False
    assert opciones["before_send"] is limpiar_evento
