"""Averigua dónde guarda Aniwin el estado de un albarán ("Pendiente" / "Facturado").

Uso, desde la carpeta del proyecto, en el equipo de Aniwin (Windows, Python de 64 bits):
    python -m albaranes.diagnostico_estado --resumen
    python -m albaranes.diagnostico_estado --albaran A6 575      # un albarán concreto

Qué hace, y qué NO hace:
  - Trabaja sobre una COPIA temporal del archivo .MDB, en solo lectura.
  - Solo lee las columnas de MARCAS de la tabla caalcl (letras sueltas, sí/no y nº de factura).
    No lee nombres, direcciones, teléfonos, importes ni descripciones.
  - --resumen cuenta cuántos albaranes hay con cada combinación de marcas.
  - --albaran enseña las marcas de un albarán concreto.
  - Los resultados no llevan datos personales y se pueden compartir.
"""

from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
from collections import Counter
from contextlib import contextmanager
from pathlib import Path

from .esquema_access import DRIVER, leer_ruta

MARCAS = (
    "cal_marca", "cal_actua", "cal_facturable", "cal_entregado",
    "cal_impreso", "cal_finobra", "cal_expor", "cal_tipo",
)
CONSULTA_MARCAS = f"SELECT {', '.join(MARCAS)}, cal_nrof FROM caalcl"


def agrupar_estados(filas) -> Counter:
    """Cuenta albaranes por combinación de marcas. Cada fila: valores de MARCAS y luego cal_nrof."""
    cuenta: Counter = Counter()
    for fila in filas:
        *marcas, nro_factura = tuple(fila)
        clave = tuple("" if m is None else m for m in marcas) + (bool(nro_factura),)
        cuenta[clave] += 1
    return cuenta


def formatear_resumen(cuenta: Counter) -> str:
    """Texto con una línea por combinación, de más a menos frecuente."""
    lineas = [f"Albaranes analizados: {sum(cuenta.values())}", ""]
    for clave, n in cuenta.most_common():
        *marcas, con_factura = clave
        partes = [f"{nombre.removeprefix('cal_')}={valor!r}" for nombre, valor in zip(MARCAS, marcas)]
        partes.append(f"con_nº_de_factura={'sí' if con_factura else 'no'}")
        lineas.append(f"{n:6d}  " + "  ".join(partes))
    return "\n".join(lineas)


@contextmanager
def copia_temporal(mdb: Path):
    """Copia el .MDB a una carpeta temporal y la borra al terminar. Nunca se abre el original."""
    with tempfile.TemporaryDirectory() as tmp:
        copia = Path(tmp) / "copia.mdb"
        shutil.copy2(mdb, copia)
        yield copia


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--config", default="config.ini")
    p.add_argument("--mdb", help="Ruta del .MDB; si no se indica, se usa la de config.ini.")
    grupo = p.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--resumen", action="store_true")
    grupo.add_argument("--albaran", nargs=2, metavar=("SERIE", "NUMERO"))
    args = p.parse_args(argv)

    try:
        mdb = Path(args.mdb) if args.mdb else leer_ruta(Path(args.config))
    except (FileNotFoundError, KeyError) as e:
        print(e, file=sys.stderr)
        return 2
    if not mdb.is_file():
        print(f"No se encuentra la base de datos: {mdb}", file=sys.stderr)
        return 2
    try:
        import pyodbc
    except ImportError:
        print("Falta pyodbc (solo Windows). Ejecuta: pip install -r requirements.txt", file=sys.stderr)
        return 2

    with copia_temporal(mdb) as copia:
        try:
            conexion = pyodbc.connect(f"DRIVER={{{DRIVER}}};DBQ={copia};ReadOnly=1;", readonly=True)
            try:
                cursor = conexion.cursor()
                if args.resumen:
                    print(formatear_resumen(agrupar_estados(cursor.execute(CONSULTA_MARCAS).fetchall())))
                else:
                    serie, numero = args.albaran[0], int(args.albaran[1])
                    fila = cursor.execute(
                        CONSULTA_MARCAS + " WHERE cal_serie = ? AND cal_nro = ?", serie, numero
                    ).fetchone()
                    if fila is None:
                        print(f"No existe el albarán {serie} / {numero}.")
                        return 1
                    for nombre, valor in zip((*MARCAS, "cal_nrof"), tuple(fila)):
                        print(f"{nombre} = {valor!r}")
            finally:
                conexion.close()
        except (pyodbc.Error, UnicodeDecodeError, ValueError) as e:
            print(f"No se pudo leer la base de datos: {e}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
