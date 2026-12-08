"""Ejecución principal (Fase 1): notas -> archivo de texto listo para pasar a Aniwin.

Uso, desde la carpeta del proyecto:
    python -m albaranes.main --dry-run                 # muestra el resultado, no escribe nada
    python -m albaranes.main                           # escribe salida/albaran_NNNN.txt
    python -m albaranes.main --comprobar-aniwin        # además comprueba en Aniwin (solo lectura)
    python -m albaranes.main --escribir-aniwin         # además AÑADE las líneas de texto en Aniwin
    python -m albaranes.main --deshacer A6 NNNN        # quita las líneas que escribió el programa

El origen se elige en config.ini, [origen] tipo:
  - keep_workspace: lee las notas de Google Keep (cuenta de servicio, solo lectura).
  - carpeta: lee archivos .txt de una carpeta (para pruebas).

Con Keep, las notas ya procesadas se apuntan en un registro local para no repetirlas (la API es de
solo lectura y no puede marcar ni archivar notas). Las que no se pueden interpretar, o cuyo albarán
no está pendiente en Aniwin, se guardan en la carpeta de errores con el motivo: nunca se descartan.

Escritura en Aniwin (--escribir-aniwin): solo añade líneas de TEXTO al final de albaranes
pendientes, y solo si en config.ini está `permitir_escritura = si`, Aniwin está cerrado y la copia de
seguridad previa sale bien. Después, B pone en Aniwin el código de cada artículo y el precio de la
mano de obra, y Aniwin recalcula totales y stock. Detalles en docs/07-escritura-aniwin.md.
"""

import argparse
import configparser
import logging
import shutil
import sys
from pathlib import Path

from collections.abc import Callable
from datetime import date

from .monitorizacion import iniciar_sentry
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
    return "\n".join([f"Albarán {nota.numero}", "", *lineas_albaran(nota, ancho)]) + "\n"


def lineas_albaran(nota: Nota, ancho: int) -> list[str]:
    """Las líneas de descripción del albarán, una por línea de Aniwin (ver `formatear_salida`)."""
    lineas: list[str] = []
    for prefijo, elementos in (
        ("", nota.trabajos),
        ("Informe técnico: ", nota.informe),
        ("Recomendaciones: ", nota.recomendaciones),
    ):
        for elemento in elementos:
            lineas.extend(lineas_de_elemento(prefijo + str(elemento), ancho))
    return lineas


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


def clave_error(nota_keep: dict) -> str:
    """Clave de registro de una nota con error: identificador + fecha de modificación.

    Así, si alguien corrige la nota en Keep, cambia su fecha y se vuelve a procesar. Las notas
    correctas se apuntan solo con su identificador y no se repiten aunque se editen después
    (para no escribir dos veces el mismo albarán en Aniwin).
    """
    return f"{nota_keep.get('name', '')}@{nota_keep.get('updateTime', '')}"


def leer_registro(ruta: Path) -> set[str]:
    """Claves de las notas de Keep ya procesadas (una por línea; ver `clave_error`)."""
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
    escribir: Callable[[Nota, list[str], str], str] | None = None,
) -> tuple[int, int, list[str]]:
    """Procesa las notas de Keep de albarán que no estén en el registro.

    Devuelve (correctas, con error, identificadores nuevos para añadir al registro). Las notas cuyo
    albarán no está pendiente en Aniwin van a errores pero NO se registran, para reintentarlas.

    `escribir(nota, líneas, id_nota)`, si se indica, añade las líneas en Aniwin y devuelve un texto
    para el log. Si falla, la nota no se registra y se reintenta en la próxima ejecución.
    """
    from .keep_formato import elegir_notas, texto_de_nota

    correctas = fallos = 0
    nuevos: list[str] = []
    for nota_keep in reversed(elegir_notas(notas, len(notas))):  # de la más antigua a la más reciente
        id_nota = nota_keep.get("name", "")
        if id_nota in registro or clave_error(nota_keep) in registro:
            continue
        titulo = nota_keep.get("title") or ""
        cuerpo = texto_de_nota(nota_keep)
        reintentar = False
        con_error = False
        try:
            nota = interpretar(cuerpo, titulo)
            motivo = comprobar(nota.numero) if comprobar else None
            if motivo and "'no existe'" in motivo:
                # No se apunta en el registro: se reintenta en la siguiente ejecución, por si el
                # albarán aún no estaba guardado en Aniwin o la copia de la base de datos era antigua.
                reintentar = True
                raise NotaInvalida(f"Albarán {nota.numero}: {motivo}. Se reintentará en la próxima ejecución.")
            if motivo:
                # Facturado u otro estado: no va a cambiar solo. Se apunta como error; si se corrige
                # la nota en Keep (por ejemplo, el número), se vuelve a leer.
                raise NotaInvalida(f"Albarán {nota.numero}: {motivo}. Revisa el número en la nota de Keep.")
        except NotaInvalida as e:
            fallos += 1
            con_error = True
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
                if escribir:
                    try:
                        log.info("Escrito en Aniwin: %s", escribir(nota, lineas_albaran(nota, ancho), id_nota))
                    except Exception as e:  # la escritura se deshace entera (rollback) en `escribir`
                        correctas -= 1
                        fallos += 1
                        reintentar = True
                        log.error("No se escribió el albarán %s en Aniwin: %s. Se reintentará.", nota.numero, e)
            log.info("Procesada: albarán %s", nota.numero)
        if not reintentar:
            nuevos.append(clave_error(nota_keep) if con_error else id_nota)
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


def procesar_keep(
    cfg: configparser.ConfigParser, dry_run: bool, comprobar_aniwin: bool, escribir_aniwin: bool = False
) -> int:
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

    escribir = None
    if escribir_aniwin and not dry_run:
        from .aniwin_lectura import estado_albaran, serie_del_anio

        serie = cfg.get("aniwin", "serie", fallback="").strip() or serie_del_anio(date.today().year)
        conexion = abrir_aniwin_para_escribir(cfg)
        cursor = conexion.cursor()

        def comprobar(numero: int) -> str | None:
            estado = estado_albaran(cursor, serie, numero)
            return None if estado.editable else f"en Aniwin está '{estado.descripcion}' (serie {serie})"

        escribir = escritor_aniwin(conexion, serie, _ruta_escrituras(cfg))
        cerrar = conexion.close
    elif comprobar_aniwin or escribir_aniwin:
        if escribir_aniwin:
            log.info("Simulación: no se escribe nada en Aniwin.")
        comprobar, cerrar = comprobador_aniwin(cfg)
    else:
        comprobar, cerrar = None, lambda: None
    try:
        correctas, fallos, nuevos = procesar_notas(
            notas, leer_registro(ruta_registro), ancho, salida, errores, dry_run, comprobar, escribir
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


def _ruta_escrituras(cfg: configparser.ConfigParser) -> Path:
    return Path(cfg.get("salida", "registro_escrituras", fallback="salida/escrituras_aniwin.jsonl"))


def abrir_aniwin_para_escribir(cfg: configparser.ConfigParser):
    """Comprueba las condiciones, hace la copia de seguridad y abre el .MDB para escribir.

    Devuelve la conexión (sin autocommit: cada albarán se confirma o se deshace entero).
    """
    import pyodbc

    from .backup import ArchivoEnUso, copia_completa, en_uso
    from .esquema_access import DRIVER

    if cfg.get("aniwin", "permitir_escritura", fallback="no").strip().lower() != "si":
        raise PermissionError("La escritura en Aniwin está desactivada: pon 'permitir_escritura = si' en [aniwin].")
    mdb = Path(cfg.get("aniwin", "ruta_mdb"))
    if en_uso(mdb):
        raise ArchivoEnUso(f"Aniwin está abierto ({mdb.name}): ciérralo en todos los equipos y vuelve a ejecutar.")
    # La misma copia que la diaria: local verificada, limpieza y segunda ubicación (si falla el NAS, se avisa y se sigue).
    copia = copia_completa(cfg, comprobar=True, externa_obligatoria=False)
    log.info("Copia de seguridad previa a la escritura: %s", copia)
    return pyodbc.connect(f"DRIVER={{{DRIVER}}};DBQ={mdb};", autocommit=False)


def escritor_aniwin(conexion, serie: str, ruta_registro: Path):
    """Función que añade las líneas de una nota en Aniwin, confirma y lo apunta en el registro."""
    import json
    from datetime import datetime

    from .escritura_aniwin import anadir_lineas

    cursor = conexion.cursor()
    ya_escritos = set()
    if ruta_registro.exists():
        for linea in ruta_registro.read_text(encoding="utf-8").splitlines():
            if linea.strip():
                e = json.loads(linea)
                ya_escritos.add((e["serie"], e["numero"]))

    def escribir(nota: Nota, lineas: list[str], id_nota: str) -> str:
        if (serie, nota.numero) in ya_escritos:
            raise RuntimeError(
                f"el programa ya escribió líneas en el albarán {serie} {nota.numero} (¿nota repetida?). "
                f"Si hay que repetirlo, primero: python -m albaranes.main --deshacer {serie} {nota.numero}"
            )
        try:
            e = anadir_lineas(cursor, serie, nota.numero, lineas)
            conexion.commit()
        except Exception:
            conexion.rollback()
            raise
        with ruta_registro.open("a", encoding="utf-8") as f:
            f.write(json.dumps({
                "fecha": datetime.now().isoformat(timespec="seconds"), "nota": id_nota, "serie": e.serie,
                "numero": e.numero, "primera_linea": e.primera_linea, "ultima_linea": e.ultima_linea,
                "lineas": lineas,
            }, ensure_ascii=False) + "\n")
        ya_escritos.add((serie, nota.numero))
        return f"albarán {e.serie} {e.numero}, líneas {e.primera_linea} a {e.ultima_linea}"

    return escribir


def deshacer_escritura(cfg: configparser.ConfigParser, serie: str, numero: int) -> int:
    """Quita la última escritura del programa en un albarán (solo las líneas que B no haya cambiado)."""
    import json

    from .escritura_aniwin import Escritura, deshacer

    ruta = _ruta_escrituras(cfg)
    entradas = [json.loads(l) for l in ruta.read_text(encoding="utf-8").splitlines() if l.strip()] if ruta.exists() else []
    entradas = [e for e in entradas if e["serie"] == serie and e["numero"] == numero]
    if not entradas:
        log.error("No hay ninguna escritura del programa en el albarán %s %s.", serie, numero)
        return 1
    ultima = entradas[-1]
    conexion = abrir_aniwin_para_escribir(cfg)
    try:
        escritura = Escritura(serie, numero, ultima["primera_linea"], ultima["ultima_linea"])
        borradas, conservadas = deshacer(conexion.cursor(), escritura, ultima["lineas"])
        conexion.commit()
    except Exception:
        conexion.rollback()
        raise
    finally:
        conexion.close()
    log.info("Albarán %s %s: %s líneas quitadas, %s conservadas (B las había cambiado).", serie, numero, borradas, conservadas)
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", default="config.ini")
    p.add_argument("--dry-run", action="store_true", help="No mueve ni escribe archivos; muestra el resultado.")
    p.add_argument(
        "--comprobar-aniwin",
        action="store_true",
        help="Comprueba en una copia del .MDB (solo lectura) que cada albarán existe y está pendiente.",
    )
    p.add_argument(
        "--escribir-aniwin",
        action="store_true",
        help="Añade las líneas de texto en Aniwin (requiere permitir_escritura = si y Aniwin cerrado).",
    )
    p.add_argument("--deshacer", nargs=2, metavar=("SERIE", "NUMERO"), help="Quita la última escritura del programa en ese albarán.")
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
    iniciar_sentry(cfg)  # solo si hay [sentry] dsn en config.ini; no envía datos de clientes

    cfg["_"] = {"ruta_config": args.config}
    if args.deshacer:
        try:
            return deshacer_escritura(cfg, args.deshacer[0], int(args.deshacer[1]))
        except Exception as e:
            log.error("No se pudo deshacer: %s", e)
            return 1
    tipo = cfg.get("origen", "tipo", fallback="carpeta")
    if tipo == "keep_workspace":
        try:
            return 1 if procesar_keep(cfg, args.dry_run, args.comprobar_aniwin, args.escribir_aniwin) else 0
        except Exception as e:  # p. ej. Aniwin abierto, escritura no permitida o copia fallida
            log.error("No se ha procesado nada: %s", e)
            if "SSL" in str(e) or isinstance(e, (ConnectionError, TimeoutError)):
                log.error(
                    "Parece un corte de la conexión con Google, no un fallo del programa. No se ha escrito "
                    "nada en Aniwin. Vuelve a ejecutar en unos minutos; si se repite, revisa la conexión, "
                    "el antivirus o el proxy."
                )
            return 3 if type(e).__name__ == "ArchivoEnUso" else 1
    if tipo == "carpeta":
        return 1 if procesar_carpeta(cfg, args.dry_run) else 0
    log.error("Origen '%s' no implementado. Usa keep_workspace o carpeta.", tipo)
    return 2


if __name__ == "__main__":
    sys.exit(main())
