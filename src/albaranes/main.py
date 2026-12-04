"""Ejecución principal (Fase 1): notas -> archivo de texto listo para pasar a Aniwin.

Uso, desde la carpeta del proyecto:
    python -m albaranes.main --dry-run                 # muestra el resultado, no escribe nada
    python -m albaranes.main                           # escribe salida/albaran_NNNN.txt
    python -m albaranes.main --comprobar-aniwin        # además comprueba en Aniwin (solo lectura)

El origen se elige en config.ini, [origen] tipo:
  - keep_workspace: lee las notas de Google Keep (cuenta de servicio, solo lectura).
  - carpeta: lee archivos .txt de una carpeta (para pruebas).

Con Keep, las notas ya procesadas se apuntan en un registro local para no repetirlas (la API es de
solo lectura y no puede marcar ni archivar notas). Las que no se pueden interpretar, o cuyo albarán
no está pendiente en Aniwin, se guardan en la carpeta de errores con el motivo: nunca se descartan.

Nunca escribe en la base de datos de Aniwin: el usuario B pasa el texto a mano.
"""

import argparse
import configparser
import logging
import shutil
import sys
from pathlib import Path

from collections.abc import Callable
from datetime import date

from .parser import Nota, NotaInvalida, interpretar
from .wrap import ajustar

log = logging.getLogger("albaranes")


def lineas_de_elemento(texto: str, ancho: int) -> list[str]:
    """Un concepto con viñeta '• ' y, si no cabe, las líneas siguientes sangradas con 2 espacios.

    Ninguna línea pasa de `ancho` caracteres: Aniwin corta lo que sobra de 90 (se ha visto en un
    albarán real, con una palabra cortada al final de la línea).
    """
    trozos = ajustar(texto, ancho - 2)
    return [("• " if k == 0 else "  ") + t for k, t in enumerate(trozos)]


def formatear_salida(nota: Nota, ancho: int) -> str:
    """Texto listo para copiar en las líneas de descripción del albarán de Aniwin.

    Formato elegido por el usuario B (04/12/2026), como en sus albaranes: cada concepto en su línea
    con '• '; los de informe técnico y recomendaciones llevan delante el título de su sección
    ("• Informe técnico: …", "• Recomendaciones: …"). Los artículos se copian tal como los dictó el
    usuario A (con su código si lo dictó); la referencia la pone B a mano en Aniwin.
    """
    partes = [f"Albarán {nota.numero}", ""]
    for prefijo, elementos in (
        ("", nota.trabajos),
        ("Informe técnico: ", nota.informe),
        ("Recomendaciones: ", nota.recomendaciones),
    ):
        for elemento in elementos:
            partes.extend(lineas_de_elemento(prefijo + str(elemento), ancho))
    return "\n".join(partes) + "\n"


def procesar_carpeta(cfg: configparser.ConfigParser, dry_run: bool) -> int:
    ancho = cfg.getint("general", "max_chars_linea", fallback=90)
    entrada = Path(cfg.get("origen", "carpeta_entrada"))
    procesadas = Path(cfg.get("origen", "carpeta_procesadas"))
    errores = Path(cfg.get("origen", "carpeta_errores"))
    salida = Path(cfg.get("salida", "carpeta_salida"))

    if not dry_run:
        for c in (procesadas, errores, salida):
            c.mkdir(parents=True, exist_ok=True)

    fallos = 0
    for ruta in sorted(entrada.glob("*.txt")):
        try:
            nota = interpretar(ruta.read_text(encoding="utf-8"))
            texto = formatear_salida(nota, ancho)
            for aviso in nota.avisos:
                log.warning("%s: %s", ruta.name, aviso)
            if dry_run:
                print(f"--- {ruta.name} ---\n{texto}")
            else:
                (salida / f"albaran_{nota.numero}.txt").write_text(texto, encoding="utf-8")
                shutil.move(str(ruta), procesadas / ruta.name)
            log.info("Procesada: %s (albarán %s)", ruta.name, nota.numero)
        except NotaInvalida as e:
            fallos += 1
            log.error("Error en %s: %s", ruta.name, e)
            if not dry_run:
                shutil.move(str(ruta), errores / ruta.name)
    return fallos


Comprobador = Callable[[int], str | None]
"""Recibe el nº de albarán y devuelve None si se puede completar, o el motivo si no."""


def _nombre_seguro(id_nota: str) -> str:
    return "".join(c if c.isalnum() or c in "-_" else "_" for c in id_nota)


def leer_registro(ruta: Path) -> set[str]:
    """Identificadores de las notas de Keep ya procesadas (uno por línea)."""
    if not ruta.exists():
        return set()
    return {l.strip() for l in ruta.read_text(encoding="utf-8").splitlines() if l.strip()}


def procesar_notas(
    notas: list[dict],
    registro: set[str],
    ancho: int,
    salida: Path,
    errores: Path,
    dry_run: bool,
    comprobar: Comprobador | None = None,
) -> tuple[int, int, list[str]]:
    """Procesa las notas de Keep de albarán que no estén en el registro.

    Devuelve (correctas, con error, identificadores nuevos para añadir al registro). Las notas cuyo
    albarán no está pendiente en Aniwin van a errores pero NO se registran, para reintentarlas.
    """
    from .keep_formato import elegir_notas, texto_de_nota

    correctas = fallos = 0
    nuevos: list[str] = []
    for nota_keep in reversed(elegir_notas(notas, len(notas))):  # de la más antigua a la más reciente
        id_nota = nota_keep.get("name", "")
        if id_nota in registro:
            continue
        titulo = nota_keep.get("title") or ""
        cuerpo = texto_de_nota(nota_keep)
        reintentar = False
        try:
            nota = interpretar(cuerpo)
            motivo = comprobar(nota.numero) if comprobar else None
            if motivo:
                # No se apunta en el registro: se reintenta en la siguiente ejecución, por si el
                # albarán aún no estaba guardado en Aniwin o la copia de la base de datos era antigua.
                reintentar = True
                raise NotaInvalida(f"Albarán {nota.numero}: {motivo}. Se reintentará en la próxima ejecución.")
        except NotaInvalida as e:
            fallos += 1
            log.error("Nota con error (%s): %s", _nombre_seguro(id_nota), e)
            if not dry_run:
                (errores / f"nota_{_nombre_seguro(id_nota)}.txt").write_text(
                    f"MOTIVO: {e}\n\n{titulo}\n{cuerpo}\n", encoding="utf-8"
                )
        else:
            correctas += 1
            texto = formatear_salida(nota, ancho)
            for aviso in nota.avisos:
                log.warning("Albarán %s: %s", nota.numero, aviso)
            if dry_run:
                print(f"--- albarán {nota.numero} ---\n{texto}")
            else:
                destino = salida / f"albaran_{nota.numero}.txt"
                if destino.exists():
                    log.warning("Ya existía %s: se sobrescribe (¿nota repetida?).", destino.name)
                destino.write_text(texto, encoding="utf-8")
            log.info("Procesada: albarán %s", nota.numero)
        if not reintentar:
            nuevos.append(id_nota)
    return correctas, fallos, nuevos


def comprobador_aniwin(cfg: configparser.ConfigParser):
    """Abre una COPIA temporal del .MDB en solo lectura y devuelve (comprobador, cerrar)."""
    import tempfile

    import pyodbc

    from .aniwin_lectura import estado_albaran, serie_del_anio
    from .esquema_access import DRIVER

    serie = cfg.get("aniwin", "serie", fallback="").strip() or serie_del_anio(date.today().year)
    tmp = tempfile.TemporaryDirectory()
    copia = Path(tmp.name) / "copia.mdb"
    shutil.copy2(cfg.get("aniwin", "ruta_mdb"), copia)
    conexion = pyodbc.connect(f"DRIVER={{{DRIVER}}};DBQ={copia};ReadOnly=1;", readonly=True)
    cursor = conexion.cursor()
    log.info("Comprobando en Aniwin (copia temporal, solo lectura), serie %s.", serie)

    def comprobar(numero: int) -> str | None:
        estado = estado_albaran(cursor, serie, numero)
        return None if estado.editable else f"en Aniwin está '{estado.descripcion}' (serie {serie})"

    def cerrar() -> None:
        conexion.close()
        tmp.cleanup()

    return comprobar, cerrar


def procesar_keep(cfg: configparser.ConfigParser, dry_run: bool, comprobar_aniwin: bool) -> int:
    from .keep_prueba import leer_config, listar_notas, obtener_credenciales

    ancho = cfg.getint("general", "max_chars_linea", fallback=90)
    salida = Path(cfg.get("salida", "carpeta_salida", fallback="salida"))
    errores = Path(cfg.get("origen", "carpeta_errores", fallback="salida/errores"))
    ruta_registro = Path(cfg.get("salida", "registro_keep", fallback="salida/notas_procesadas.txt"))
    if not dry_run:
        for c in (salida, errores, ruta_registro.parent):
            c.mkdir(parents=True, exist_ok=True)

    archivo, usuario = leer_config(Path(cfg.get("_", "ruta_config")))
    notas = listar_notas(obtener_credenciales(archivo, usuario))

    comprobar, cerrar = comprobador_aniwin(cfg) if comprobar_aniwin else (None, lambda: None)
    try:
        correctas, fallos, nuevos = procesar_notas(
            notas, leer_registro(ruta_registro), ancho, salida, errores, dry_run, comprobar
        )
    finally:
        cerrar()

    if not dry_run and nuevos:
        with ruta_registro.open("a", encoding="utf-8") as f:
            f.writelines(f"{n}\n" for n in nuevos)
    log.info(
        "Resumen: %s correctas, %s con error, %s apuntadas en el registro (las demás se reintentarán).",
        correctas, fallos, len(nuevos),
    )
    return fallos


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", default="config.ini")
    p.add_argument("--dry-run", action="store_true", help="No mueve ni escribe archivos; muestra el resultado.")
    p.add_argument(
        "--comprobar-aniwin",
        action="store_true",
        help="Comprueba en una copia del .MDB (solo lectura) que cada albarán existe y está pendiente.",
    )
    args = p.parse_args(argv)

    cfg = configparser.ConfigParser(interpolation=None)
    if not cfg.read(args.config, encoding="utf-8"):
        print(f"No se encuentra {args.config}. Copia config.example.ini a config.ini.", file=sys.stderr)
        return 2

    log_dir = Path(cfg.get("general", "log_dir", fallback="logs"))
    log_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.FileHandler(log_dir / "albaranes.log", encoding="utf-8"), logging.StreamHandler()],
    )
    # Mensaje informativo de la librería de Google sin importancia ("file_cache is only supported…").
    logging.getLogger("googleapiclient.discovery_cache").setLevel(logging.ERROR)

    cfg["_"] = {"ruta_config": args.config}
    tipo = cfg.get("origen", "tipo", fallback="carpeta")
    if tipo == "keep_workspace":
        return 1 if procesar_keep(cfg, args.dry_run, args.comprobar_aniwin) else 0
    if tipo == "carpeta":
        return 1 if procesar_carpeta(cfg, args.dry_run) else 0
    log.error("Origen '%s' no implementado. Usa keep_workspace o carpeta.", tipo)
    return 2


if __name__ == "__main__":
    sys.exit(main())
