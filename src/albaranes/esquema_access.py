"""Exporta la ESTRUCTURA (sin datos) de la base de datos de Aniwin, para planificar la Fase 2.

Uso, desde la carpeta del proyecto, en el equipo de Aniwin (Windows, Python de 64 bits):
    python -m albaranes.esquema_access                   # usa la ruta de config.ini ([aniwin] ruta_mdb)
    python -m albaranes.esquema_access --contar          # además, nº de filas de cada tabla

Qué hace, y qué NO hace:
  - Trabaja sobre una COPIA temporal del archivo .MDB, nunca sobre el original.
  - Conecta en modo solo lectura y solo consulta la estructura (tablas y columnas).
  - No lee el contenido de ninguna fila. Con --contar solo pregunta cuántas filas hay.
  - Escribe esquema_aniwin.txt, que se puede compartir porque no lleva datos de clientes.
"""

from __future__ import annotations

import argparse
import configparser
import shutil
import sys
import tempfile
from pathlib import Path

DRIVER = "Microsoft Access Driver (*.mdb, *.accdb)"


def formatear_esquema(
    tablas: dict[str, list[tuple[str, str, int | None]]],
    filas: dict[str, int] | None = None,
) -> str:
    """Texto legible con las tablas y sus columnas (nombre, tipo, tamaño). Función pura, fácil de probar."""
    lineas = [f"Tablas: {len(tablas)}", ""]
    for nombre in sorted(tablas, key=str.lower):
        extra = f"  ({filas[nombre]} filas)" if filas and nombre in filas else ""
        lineas.append(f"## {nombre}{extra}")
        for col, tipo, tam in tablas[nombre]:
            lineas.append(f"  - {col}  [{tipo}{'' if tam is None else f', {tam}'}]")
        lineas.append("")
    return "\n".join(lineas)


def leer_ruta(config: Path) -> Path:
    cfg = configparser.ConfigParser(interpolation=None)
    if not cfg.read(config, encoding="utf-8"):
        raise FileNotFoundError(f"No se encuentra {config}. Copia config.example.ini a config.ini.")
    try:
        return Path(cfg["aniwin"]["ruta_mdb"].strip())
    except KeyError:
        raise KeyError(f"Falta 'ruta_mdb' en el bloque [aniwin] de {config}.") from None


def columnas_de(cursor, nombre: str) -> list[tuple[str, str, int | None]]:
    """Columnas de una tabla sin leer ninguna fila: `WHERE 1=0` no devuelve datos, solo la estructura.

    Se evita `cursor.columns()` porque el controlador de Access devuelve en algunas tablas textos de
    descripción que `pyodbc` no logra decodificar (UnicodeDecodeError).
    """
    cursor.execute(f"SELECT * FROM [{nombre}] WHERE 1=0")
    return [(d[0], getattr(d[1], "__name__", str(d[1])), d[3]) for d in cursor.description]


def leer_esquema(copia: Path, contar: bool):
    """Lee tablas y columnas de la copia, en modo solo lectura. Importa pyodbc solo aquí.

    Si una tabla no se puede leer, se anota en el resultado y se continúa con las demás.
    """
    import pyodbc

    errores_tolerados = (pyodbc.Error, UnicodeDecodeError)
    conexion = pyodbc.connect(f"DRIVER={{{DRIVER}}};DBQ={copia};ReadOnly=1;", readonly=True)
    try:
        cursor = conexion.cursor()
        nombres = [t.table_name for t in cursor.tables(tableType="TABLE")]
        tablas: dict[str, list[tuple[str, str, int | None]]] = {}
        for nombre in nombres:
            try:
                tablas[nombre] = columnas_de(cursor, nombre)
            except errores_tolerados as e:
                tablas[nombre] = [(f"(no se pudo leer la estructura: {type(e).__name__})", "?", None)]
        filas: dict[str, int] | None = None
        if contar:
            filas = {}
            for nombre in nombres:
                try:
                    filas[nombre] = cursor.execute(f"SELECT COUNT(*) FROM [{nombre}]").fetchone()[0]
                except errores_tolerados:
                    pass  # tabla sin permiso o dañada: se omite el recuento
        return tablas, filas
    finally:
        conexion.close()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--config", default="config.ini")
    p.add_argument("--mdb", help="Ruta del .MDB; si no se indica, se usa la de config.ini.")
    p.add_argument("--salida", default="esquema_aniwin.txt")
    p.add_argument("--contar", action="store_true", help="Incluye el nº de filas de cada tabla.")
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

    with tempfile.TemporaryDirectory() as tmp:
        copia = Path(tmp) / "copia.mdb"
        shutil.copy2(mdb, copia)
        try:
            tablas, filas = leer_esquema(copia, args.contar)
        except pyodbc.Error as e:
            print(f"No se pudo leer la base de datos: {e}", file=sys.stderr)
            print(
                f"Comprueba que está instalado el controlador '{DRIVER}' y que coincide con tu Python "
                "(ambos de 64 bits).",
                file=sys.stderr,
            )
            return 1

    Path(args.salida).write_text(formatear_esquema(tablas, filas), encoding="utf-8")
    print(f"Estructura guardada en {args.salida} ({len(tablas)} tablas). Revisa que no contenga datos personales antes de compartirla.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
