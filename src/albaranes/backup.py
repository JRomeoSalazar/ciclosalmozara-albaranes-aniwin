"""Copias de seguridad del archivo .MDB de Aniwin.

Uso, desde la carpeta del proyecto:
    python -m albaranes.backup              # copia + limpieza de copias antiguas
    python -m albaranes.backup --verificar  # además abre la copia (solo lectura) y cuenta albaranes

Solo copia (lectura del original). Nunca modifica ni borra el archivo de Aniwin.
Pensado para ejecutarse a diario con el Programador de tareas de Windows (ver docs/04-copias-seguridad.md).

Códigos de salida: 0 bien, 1 error, 2 falta configuración, 3 Aniwin en uso (no se copia; reintentar).
"""

import argparse
import configparser
import logging
import sys
import re
import shutil
from datetime import datetime
from pathlib import Path

log = logging.getLogger(__name__)

EXTENSIONES_BLOQUEO = (".ldb", ".laccdb")
RE_COPIA = re.compile(r"_(\d{4})-(\d{2})-(\d{2})_(\d{4})$")


class ArchivoEnUso(RuntimeError):
    """Aniwin/Access tiene el archivo abierto; reintentar más tarde."""


def en_uso(mdb: Path) -> bool:
    return any(mdb.with_suffix(ext).exists() for ext in EXTENSIONES_BLOQUEO)


def hacer_copia(mdb: Path, carpeta_copias: Path, ahora: datetime | None = None) -> Path:
    """Copia `mdb` a `carpeta_copias` con fecha y hora en el nombre y verifica el tamaño."""
    if not mdb.is_file():
        raise FileNotFoundError(f"No existe la base de datos: {mdb}")
    if en_uso(mdb):
        raise ArchivoEnUso(f"{mdb.name} está en uso; se reintentará más tarde.")

    ahora = ahora or datetime.now()
    carpeta_copias.mkdir(parents=True, exist_ok=True)
    destino = carpeta_copias / f"{mdb.stem.strip()}_{ahora:%Y-%m-%d_%H%M}{mdb.suffix.lower()}"
    shutil.copy2(mdb, destino)

    if destino.stat().st_size != mdb.stat().st_size:
        destino.unlink()
        raise OSError("La copia no coincide en tamaño con el original; se ha descartado.")
    log.info("Copia creada: %s", destino)
    return destino


def _fecha_copia(ruta: Path) -> datetime | None:
    m = RE_COPIA.search(ruta.stem)
    if not m:
        return None
    a, mes, d, hm = m.groups()
    return datetime(int(a), int(mes), int(d), int(hm[:2]), int(hm[2:]))


RECIENTES = 10  # además de una por día, se guardan siempre las últimas copias (varias el mismo día)


def depurar(carpeta_copias: Path, diarias: int = 30, mensuales: int = 12) -> list[Path]:
    """Elimina copias antiguas. Conserva:

    - las `RECIENTES` últimas copias, aunque sean del mismo día (p. ej. las de antes de cada escritura);
    - la última copia de cada uno de los `diarias` últimos días con copia;
    - la copia más antigua de cada mes, de los `mensuales` meses más antiguos que haya.

    Solo toca archivos con el patrón `*_AAAA-MM-DD_HHMM.mdb` dentro de `carpeta_copias`.
    Devuelve las copias eliminadas.
    """
    copias = sorted(
        (c for c in carpeta_copias.glob("*.mdb") if _fecha_copia(c)),
        key=lambda c: _fecha_copia(c),
        reverse=True,
    )
    conservar = set(copias[:RECIENTES])
    dias_vistos: set = set()
    for c in copias:  # de la más reciente a la más antigua: la primera de cada día es la última de ese día
        dia = _fecha_copia(c).date()
        if dia not in dias_vistos and len(dias_vistos) < diarias:
            dias_vistos.add(dia)
            conservar.add(c)
    vistos_mes: set[tuple[int, int]] = set()
    for c in reversed(copias):  # la más antigua de cada mes
        f = _fecha_copia(c)
        clave = (f.year, f.month)
        if clave not in vistos_mes and len(vistos_mes) < mensuales:
            vistos_mes.add(clave)
            conservar.add(c)

    eliminadas = [c for c in copias if c not in conservar]
    for c in eliminadas:
        c.unlink()
        log.info("Copia antigua eliminada: %s", c)
    return eliminadas


def verificar(copia: Path) -> int:
    """Abre la copia en SOLO LECTURA y devuelve cuántos albaranes de cliente tiene (tabla caalcl).

    Si la copia estuviera dañada, Access no podría abrirla y se lanzaría un error.
    """
    import pyodbc

    from .esquema_access import DRIVER

    conexion = pyodbc.connect(f"DRIVER={{{DRIVER}}};DBQ={copia};ReadOnly=1;", readonly=True)
    try:
        return conexion.cursor().execute("SELECT COUNT(*) FROM caalcl").fetchone()[0]
    finally:
        conexion.close()


def copia_completa(cfg: configparser.ConfigParser, comprobar: bool = True, externa_obligatoria: bool = True) -> Path:
    """Copia el .MDB, la verifica, limpia las antiguas y la duplica en la segunda ubicación.

    Es la misma copia para la tarea diaria y para antes de escribir en Aniwin. Lanza `ArchivoEnUso`
    si Aniwin está abierto y `OSError`/`RuntimeError` si la copia local falla o no se puede abrir.
    Si falla la segunda ubicación: con `externa_obligatoria` es un error; si no, solo un aviso
    (antes de escribir basta con la copia local verificada, para no depender de que el NAS esté encendido).
    """
    mdb = Path(cfg.get("aniwin", "ruta_mdb"))
    carpeta = Path(cfg.get("copias", "carpeta_copias"))
    diarias = cfg.getint("copias", "conservar_diarias", fallback=30)
    mensuales = cfg.getint("copias", "conservar_mensuales", fallback=12)
    externa = cfg.get("copias", "carpeta_copias_externa", fallback="").strip()

    copia = hacer_copia(mdb, carpeta)
    if comprobar:
        try:
            log.info("Copia verificada: se abre bien y tiene %s albaranes de cliente.", verificar(copia))
        except Exception as e:  # cualquier fallo al abrirla significa que la copia no sirve
            raise RuntimeError(f"La copia {copia.name} no se puede abrir ({type(e).__name__}: {e}).") from e
    depurar(carpeta, diarias, mensuales)
    if externa:
        try:
            destino = Path(externa)
            destino.mkdir(parents=True, exist_ok=True)
            shutil.copy2(copia, destino / copia.name)
            depurar(destino, diarias, mensuales)
            log.info("Copia duplicada en la segunda ubicación: %s", destino)
        except OSError as e:
            if externa_obligatoria:
                raise
            log.warning("No se pudo copiar a la segunda ubicación %s (%s). Se sigue: la copia local está bien.", externa, e)
    return copia


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--config", default="config.ini")
    p.add_argument("--verificar", action="store_true", help="Abre la copia en solo lectura para comprobarla.")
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
        handlers=[logging.FileHandler(log_dir / "copias.log", encoding="utf-8"), logging.StreamHandler()],
    )

    try:
        copia_completa(cfg, comprobar=args.verificar)
    except (configparser.NoSectionError, configparser.NoOptionError) as e:
        log.error("Falta configuración: %s", e)
        return 2
    except ArchivoEnUso as e:
        log.warning("%s Cierra Aniwin o espera a la siguiente ejecución.", e)
        return 3
    except (OSError, RuntimeError) as e:
        log.error("No se pudo hacer la copia: %s", e)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
