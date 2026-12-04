"""Compara dos copias del .MDB de Aniwin para saber qué cambia Aniwin al guardar algo (SOLO LECTURA).

Sirve para preparar la escritura en la base de datos (ver docs/07-escritura-aniwin.md): antes de que
el programa escriba nada, hay que saber exactamente qué tablas y campos toca Aniwin cuando el
usuario B añade una línea a un albarán.

Uso, desde la carpeta del proyecto:
    1. Con Aniwin cerrado, copia el .MDB como "antes.mdb".
    2. Abre Aniwin, añade UNA línea de texto a un albarán pendiente, guarda y cierra Aniwin.
    3. Copia el .MDB como "despues.mdb".
    4. python -m albaranes.comparar_mdb antes.mdb despues.mdb

Por privacidad, los textos de más de 3 caracteres no se muestran: solo su longitud ("<texto 25>").
Se muestran los números, las fechas y los textos cortos (códigos como "MO" o la serie "A6").
"""

from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
from collections import Counter
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

MAX_FILAS_DETALLE = 10


def enmascarar_valor(valor) -> str:
    """Valor de una celda listo para mostrar sin datos personales."""
    if valor is None:
        return "NULL"
    if isinstance(valor, bool):
        return str(valor)
    if isinstance(valor, (int, float, Decimal)):
        return str(valor)
    if isinstance(valor, (date, datetime)):
        return valor.isoformat()
    if isinstance(valor, (bytes, bytearray)):
        return f"<binario {len(valor)}>"
    texto = str(valor).rstrip()
    return repr(texto) if len(texto) <= 3 else f"<texto {len(texto)}>"


def diferencias(columnas: list[str], antes: list[tuple], despues: list[tuple]) -> list[str]:
    """Líneas que describen las filas quitadas (-) y añadidas (+) de una tabla.

    Si se han quitado y añadido el mismo nº de filas (lo normal al modificar), se indica además qué
    columnas cambian entre cada pareja.
    """
    a, d = Counter(antes), Counter(despues)
    quitadas = sorted((a - d).elements(), key=repr)
    nuevas = sorted((d - a).elements(), key=repr)
    if not quitadas and not nuevas:
        return []
    salida = [f"  filas quitadas: {len(quitadas)}   filas añadidas: {len(nuevas)}"]
    if len(quitadas) + len(nuevas) > 2 * MAX_FILAS_DETALLE:
        salida.append("  (demasiadas diferencias para mostrarlas en detalle)")
        return salida

    def fila(signo: str, f: tuple) -> str:
        return f"  {signo} " + ", ".join(f"{c}={enmascarar_valor(v)}" for c, v in zip(columnas, f))

    salida += [fila("-", f) for f in quitadas] + [fila("+", f) for f in nuevas]
    if quitadas and len(quitadas) == len(nuevas):
        for x, y in zip(quitadas, nuevas):
            cambian = [c for c, u, v in zip(columnas, x, y) if u != v]
            salida.append(f"  columnas que cambian: {', '.join(cambian)}")
    return salida


def leer_tablas(mdb: Path) -> dict[str, tuple[list[str], list[tuple]]]:
    """Todas las tablas de una COPIA temporal de `mdb`, abierta en solo lectura."""
    import pyodbc

    from .esquema_access import DRIVER

    tablas: dict[str, tuple[list[str], list[tuple]]] = {}
    with tempfile.TemporaryDirectory() as tmp:
        copia = Path(tmp) / "copia.mdb"
        shutil.copy2(mdb, copia)
        conexion = pyodbc.connect(f"DRIVER={{{DRIVER}}};DBQ={copia};ReadOnly=1;", readonly=True)
        try:
            cursor = conexion.cursor()
            nombres = [t.table_name for t in cursor.tables(tableType="TABLE")]
            for nombre in nombres:
                try:
                    filas = cursor.execute(f"SELECT * FROM [{nombre}]").fetchall()
                    columnas = [c[0] for c in cursor.description]
                    tablas[nombre] = (columnas, [tuple(f) for f in filas])
                except pyodbc.Error as e:
                    print(f"(no se pudo leer {nombre}: {type(e).__name__})", file=sys.stderr)
        finally:
            conexion.close()
    return tablas


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("antes", type=Path)
    p.add_argument("despues", type=Path)
    args = p.parse_args(argv)
    for ruta in (args.antes, args.despues):
        if not ruta.is_file():
            print(f"No existe {ruta}", file=sys.stderr)
            return 2

    antes, despues = leer_tablas(args.antes), leer_tablas(args.despues)
    cambios = 0
    for nombre in sorted(set(antes) | set(despues)):
        if nombre not in antes or nombre not in despues:
            print(f"Tabla {nombre}: solo existe en {'después' if nombre in despues else 'antes'}")
            cambios += 1
            continue
        columnas = despues[nombre][0]
        if antes[nombre][0] != columnas:
            print(f"Tabla {nombre}: cambian las columnas")
            cambios += 1
            continue
        lineas = diferencias(columnas, antes[nombre][1], despues[nombre][1])
        if lineas:
            cambios += 1
            print(f"Tabla {nombre}:")
            print("\n".join(lineas))
    print(f"\nTablas con cambios: {cambios} de {len(set(antes) | set(despues))}.")
    print("Revisa la salida antes de compartirla.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
