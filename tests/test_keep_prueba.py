import pytest

from albaranes.keep_prueba import leer_rutas, resumir


def test_leer_rutas_relativas_a_config(tmp_path):
    cfg = tmp_path / "config.ini"
    cfg.write_text(
        "[google-keep-oauth]\n"
        "client_secret_file = credentials/client_secret.json\n"
        "token_file = credentials/token.json\n",
        encoding="utf-8",
    )
    secreto, token = leer_rutas(cfg)
    assert secreto == tmp_path / "credentials" / "client_secret.json"
    assert token == tmp_path / "credentials" / "token.json"


def test_falta_el_bloque(tmp_path):
    cfg = tmp_path / "config.ini"
    cfg.write_text("[general]\nmax_chars_linea = 90\n", encoding="utf-8")
    with pytest.raises(KeyError):
        leer_rutas(cfg)


def test_resumen_no_muestra_titulos_por_defecto():
    notas = [{"title": "Albarán XXXX - Nombre cliente"}, {"title": "Compra"}, {"title": "Albarán 1", "trashed": True}]
    texto = "\n".join(resumir(notas))
    assert "Notas encontradas (sin papelera): 2" in texto
    assert "empieza por 'Albarán': 1" in texto
    assert "Nombre cliente" not in texto


def test_resumen_con_titulos():
    texto = "\n".join(resumir([{"title": "Albarán XXXX - Nombre cliente"}], mostrar_titulos=True))
    assert "Albarán XXXX - Nombre cliente" in texto
