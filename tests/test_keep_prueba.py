import pytest

from albaranes.keep_prueba import leer_config, resumir


def _config(tmp_path, texto):
    cfg = tmp_path / "config.ini"
    cfg.write_text(texto, encoding="utf-8")
    return cfg


def test_leer_config_rutas_relativas_a_config(tmp_path):
    cfg = _config(
        tmp_path,
        "[google-keep]\n"
        "service_account_file = credentials/service_account.json\n"
        "usuario = persona@dominio.example\n",
    )
    archivo, usuario = leer_config(cfg)
    assert archivo == tmp_path / "credentials" / "service_account.json"
    assert usuario == "persona@dominio.example"


def test_falta_el_bloque(tmp_path):
    cfg = _config(tmp_path, "[general]\nmax_chars_linea = 90\n")
    with pytest.raises(KeyError):
        leer_config(cfg)


def test_falta_el_usuario(tmp_path):
    cfg = _config(tmp_path, "[google-keep]\nservice_account_file = credentials/service_account.json\n")
    with pytest.raises(KeyError):
        leer_config(cfg)


def test_resumen_no_muestra_titulos_por_defecto():
    notas = [{"title": "Albarán XXXX - Nombre cliente"}, {"title": "Compra"}, {"title": "Albarán 1", "trashed": True}]
    texto = "\n".join(resumir(notas))
    assert "Notas encontradas (sin papelera): 2" in texto
    assert "empieza por 'Albarán': 1" in texto
    assert "Nombre cliente" not in texto


def test_resumen_con_titulos():
    texto = "\n".join(resumir([{"title": "Albarán XXXX - Nombre cliente"}], mostrar_titulos=True))
    assert "Albarán XXXX - Nombre cliente" in texto
