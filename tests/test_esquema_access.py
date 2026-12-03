import pytest

from albaranes.esquema_access import columnas_de, formatear_esquema, leer_ruta


class CursorFalso:
    """Imita el cursor de pyodbc: guarda la consulta y expone `description` como lo haría un SELECT."""

    def __init__(self, description):
        self.description = description
        self.consultas: list[str] = []

    def execute(self, consulta):
        self.consultas.append(consulta)
        return self


def test_columnas_sin_leer_filas():
    cursor = CursorFalso([("cal_nro", int, None, 4, 10, 0, True), ("cal_rsocial", str, None, 50, 0, 0, True)])
    columnas = columnas_de(cursor, "caalcl")
    assert columnas == [("cal_nro", "int", 4), ("cal_rsocial", "str", 50)]
    assert cursor.consultas == ["SELECT * FROM [caalcl] WHERE 1=0"]


def test_formatea_tablas_y_columnas_ordenadas():
    tablas = {
        "zeta": [("a", "TEXT", 10)],
        "Alfa": [("cal_nro", "INTEGER", None), ("cal_fecha", "DATETIME", None)],
    }
    texto = formatear_esquema(tablas)
    assert texto.startswith("Tablas: 2")
    assert texto.index("## Alfa") < texto.index("## zeta")
    assert "  - cal_nro  [INTEGER]" in texto
    assert "  - a  [TEXT, 10]" in texto


def test_incluye_el_numero_de_filas_si_se_pide():
    texto = formatear_esquema({"t": [("c", "TEXT", 5)]}, {"t": 42})
    assert "## t  (42 filas)" in texto


def test_leer_ruta_con_espacio_antes_de_la_extension(tmp_path):
    cfg = tmp_path / "config.ini"
    cfg.write_text("[aniwin]\nruta_mdb = C:\\AniwinNET\\BASE .MDB\n", encoding="utf-8")
    assert str(leer_ruta(cfg)).endswith("BASE .MDB")


def test_falta_la_ruta(tmp_path):
    cfg = tmp_path / "config.ini"
    cfg.write_text("[general]\nmax_chars_linea = 90\n", encoding="utf-8")
    with pytest.raises(KeyError):
        leer_ruta(cfg)
