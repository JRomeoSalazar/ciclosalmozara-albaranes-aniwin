"""Pruebas con una base de datos SQLite en memoria que imita las tablas caalcl y lialcl."""

import sqlite3

import pytest

from albaranes.escritura_aniwin import VALORES_LINEA_TEXTO, NoSePuedeEscribir, anadir_lineas, deshacer


@pytest.fixture
def cursor():
    con = sqlite3.connect(":memory:")
    cur = con.cursor()
    cur.execute("CREATE TABLE caalcl (cal_serie, cal_nro, cal_marca, cal_nrof, cal_repre)")
    columnas = ["lal_serie", "lal_nro", "lal_linea", "lal_des", "lal_repre", *VALORES_LINEA_TEXTO]
    cur.execute(f"CREATE TABLE lialcl ({', '.join(columnas)})")
    cur.executemany(
        "INSERT INTO caalcl VALUES (?, ?, ?, ?, ?)",
        [("A6", 1, "P", 0, 2), ("A6", 2, "F", 77, 0), ("A6", 3, "P", 0, 0)],
    )
    cur.execute("INSERT INTO lialcl (lal_serie, lal_nro, lal_linea, lal_cod, lal_des) VALUES ('A6', 1, 1, 'ART', 'Artículo')")
    return cur


def _lineas(cur, nro):
    return cur.execute(
        "SELECT lal_linea, lal_des, lal_cod, lal_cant, lal_marca, lal_repre FROM lialcl WHERE lal_nro = ? ORDER BY lal_linea",
        (nro,),
    ).fetchall()


def test_anade_detras_de_las_lineas_existentes_como_texto(cursor):
    e = anadir_lineas(cursor, "A6", 1, ["• Uno", "• Dos"])
    assert (e.primera_linea, e.ultima_linea) == (2, 3)
    assert _lineas(cursor, 1) == [
        (1, "Artículo", "ART", None, None, None),
        (2, "• Uno", "", 0.0, None, 2),
        (3, "• Dos", "", 0.0, None, 2),
    ]


def test_albaran_vacio_empieza_en_la_linea_1(cursor):
    assert anadir_lineas(cursor, "A6", 3, ["x"]).primera_linea == 1


def test_no_escribe_en_facturados_ni_inexistentes(cursor):
    with pytest.raises(NoSePuedeEscribir, match="no está pendiente"):
        anadir_lineas(cursor, "A6", 2, ["x"])
    with pytest.raises(NoSePuedeEscribir, match="no existe"):
        anadir_lineas(cursor, "A6", 99, ["x"])
    assert _lineas(cursor, 2) == [] and _lineas(cursor, 99) == []


def test_rechaza_lineas_demasiado_largas(cursor):
    with pytest.raises(NoSePuedeEscribir, match="más de 100"):
        anadir_lineas(cursor, "A6", 3, ["x" * 101])


def test_deshacer_respeta_lo_que_ha_cambiado_b(cursor):
    lineas = ["• Uno", "• Dos", "• Tres"]
    e = anadir_lineas(cursor, "A6", 3, lineas)
    # B convierte la línea 2 en artículo:
    cursor.execute("UPDATE lialcl SET lal_cod = 'ART', lal_des = 'DESCRIPCION' WHERE lal_nro = 3 AND lal_linea = 2")
    assert deshacer(cursor, e, lineas) == (2, 1)
    assert [l[0] for l in _lineas(cursor, 3)] == [2]


def test_escritor_no_escribe_dos_veces_el_mismo_albaran(cursor, tmp_path):
    from albaranes.main import escritor_aniwin
    from albaranes.parser import Nota

    registro = tmp_path / "escrituras.jsonl"
    escribir = escritor_aniwin(cursor.connection, "A6", registro)
    assert escribir(Nota(numero=3), ["• Uno"], "notes/x") == "albarán A6 3, líneas 1 a 1"
    with pytest.raises(RuntimeError, match="ya escribió"):
        escribir(Nota(numero=3), ["• Uno"], "notes/y")
    # También tras reiniciar el programa, porque se lee el registro:
    with pytest.raises(RuntimeError, match="ya escribió"):
        escritor_aniwin(cursor.connection, "A6", registro)(Nota(numero=3), ["• Uno"], "notes/z")
    assert len(_lineas(cursor, 3)) == 1
