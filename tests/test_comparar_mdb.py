from datetime import date
from decimal import Decimal

from albaranes.comparar_mdb import diferencias, enmascarar_valor


def test_enmascara_textos_largos_y_muestra_el_resto():
    assert enmascarar_valor("Nombre cliente") == "<texto 14>"
    assert enmascarar_valor("MO") == "'MO'"
    assert enmascarar_valor(Decimal("46.28")) == "46.28"
    assert enmascarar_valor(date(2026, 12, 4)) == "2026-12-04"
    assert enmascarar_valor(None) == "NULL"


def test_sin_cambios():
    assert diferencias(["a"], [(1,), (2,)], [(2,), (1,)]) == []


def test_linea_nueva_y_fila_modificada():
    cols = ["serie", "nro", "linea", "des"]
    antes = [("A6", 1, 1, "Texto de ejemplo")]
    despues = [("A6", 1, 1, "Texto de ejemplo"), ("A6", 1, 2, "Otra línea de ejemplo")]
    salida = diferencias(cols, antes, despues)
    assert salida[0] == "  filas quitadas: 0   filas añadidas: 1"
    assert "  + serie='A6', nro=1, linea=2, des=<texto 21>" in salida

    salida = diferencias(["nro", "total"], [(1, 10)], [(1, 12)])
    assert "  columnas que cambian: total" in salida
