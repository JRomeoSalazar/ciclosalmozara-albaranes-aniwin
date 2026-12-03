"""Averigua dónde guarda Aniwin el estado de un albarán ("Pendiente" / "Facturado").

Uso, desde la carpeta del proyecto, en el equipo de Aniwin (Windows, Python de 64 bits):
    python -m albaranes.diagnostico_estado --resumen
    python -m albaranes.diagnostico_estado --albaran A6 575      # un albarán concreto
    python -m albaranes.diagnostico_estado --pendientes          # cómo son los albaranes pendientes

Qué hace, y qué NO hace:
  - Trabaja sobre una COPIA temporal del archivo .MDB, en solo lectura.
  - Solo lee las columnas de MARCAS de la tabla caalcl (letras sueltas, sí/no y nº de factura).
    No lee nombres, direcciones, teléfonos, importes ni descripciones.
  - --resumen cuenta cuántos albaranes hay con cada combinación de marcas.
  - --albaran enseña las marcas de un albarán concreto.
  - --pendientes enseña, de cada albarán pendiente, su serie, nº, fecha, cuántas líneas tiene y si
    tiene cliente asignado (sí/no), y los contadores de numeración. Sin nombres ni importes.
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


def resumir_pendientes(pendientes, lineas, contadores, maximos) -> str:
    """Texto sobre los albaranes pendientes. Función pura, sin acceso a la base de datos.

    pendientes: lista de (serie, nº, fecha, tiene_cliente)
    lineas:     dict {(serie, nº): nº de líneas}
    contadores: dict {serie: siguiente nº según Aniwin}
    maximos:    dict {serie: mayor nº guardado en caalcl}
    """
    sin_lineas = sum(1 for s, n, _f, _c in pendientes if not lineas.get((s, n)))
    sin_cliente = sum(1 for _s, _n, _f, c in pendientes if not c)
    out = ["Numeración (último nº usado según el contador de Aniwin y mayor nº guardado):"]
    for serie in sorted(set(contadores) | set(maximos)):
        out.append(f"  {serie}: contador={contadores.get(serie, '?')}  mayor guardado={maximos.get(serie, '?')}")
    out += [
        "",
        f"Albaranes pendientes: {len(pendientes)}",
        f"  sin líneas: {sin_lineas}   con líneas: {len(pendientes) - sin_lineas}",
        f"  sin cliente: {sin_cliente}   con cliente: {len(pendientes) - sin_cliente}",
        "",
        "Los 40 más recientes (serie, nº, fecha, líneas, cliente):",
    ]
    recientes = sorted(pendientes, key=lambda x: (str(x[2]), x[0], x[1]), reverse=True)[:40]
    for serie, nro, fecha, con_cliente in recientes:
        out.append(
            f"  {serie} {nro}  {str(fecha)[:10]}  líneas={lineas.get((serie, nro), 0)}  "
            f"cliente={'sí' if con_cliente else 'no'}"
        )
    return "\n".join(out)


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
    grupo.add_argument("--pendientes", action="store_true")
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
                elif args.pendientes:
                    pendientes = [
                        (f[0], f[1], f[2], bool((f[3] or "").strip()))
                        for f in cursor.execute(
                            "SELECT cal_serie, cal_nro, cal_fecha, cal_cliente FROM caalcl WHERE cal_marca = 'P'"
                        ).fetchall()
                    ]
                    lineas = {
                        (f[0], f[1]): f[2]
                        for f in cursor.execute(
                            "SELECT lal_serie, lal_nro, COUNT(*) FROM lialcl GROUP BY lal_serie, lal_nro"
                        ).fetchall()
                    }
                    contadores = {f[0]: f[1] for f in cursor.execute("SELECT ctd_serie, ctd_nroalb FROM contad").fetchall()}
                    maximos = {
                        f[0]: f[1]
                        for f in cursor.execute("SELECT cal_serie, MAX(cal_nro) FROM caalcl GROUP BY cal_serie").fetchall()
                    }
                    print(resumir_pendientes(pendientes, lineas, contadores, maximos))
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
