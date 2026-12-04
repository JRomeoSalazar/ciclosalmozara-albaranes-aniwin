"""Prueba mínima de la API de Google Keep (SOLO LECTURA) con cuenta de servicio.

Uso, desde la carpeta del proyecto:
    python -m albaranes.keep_prueba             # resumen, sin mostrar títulos
    python -m albaranes.keep_prueba --titulos   # muestra los títulos en TU pantalla

Qué hace:
  1. Lee en config.ini el archivo de la cuenta de servicio y el correo de la cuenta cuyas notas se leen.
  2. Se identifica con la cuenta de servicio "en nombre de" ese usuario (delegación en todo el dominio,
     autorizada antes en la consola de administración). No abre el navegador ni pide contraseña.
  3. Lista las notas de Keep. No crea, modifica ni borra nada (ámbito keep.readonly).

Por privacidad, por defecto NO se muestran los títulos (pueden llevar nombres de clientes).
"""

from __future__ import annotations

import argparse
import configparser
import sys
from pathlib import Path

AMBITO = "https://www.googleapis.com/auth/keep.readonly"
SECCION = "google-keep"
MAX_PAGINAS = 3
REINTENTOS = 4


def leer_config(config: Path) -> tuple[Path, str]:
    """Devuelve (archivo de la cuenta de servicio, correo del usuario) a partir de config.ini.

    Las rutas relativas se entienden desde la carpeta donde está config.ini.
    """
    cfg = configparser.ConfigParser(interpolation=None)
    if not cfg.read(config, encoding="utf-8"):
        raise FileNotFoundError(f"No se encuentra {config}. Copia config.example.ini a config.ini.")
    if SECCION not in cfg:
        raise KeyError(f"Falta el bloque [{SECCION}] en {config}.")
    seccion = cfg[SECCION]
    for clave in ("service_account_file", "usuario"):
        if not seccion.get(clave, "").strip():
            raise KeyError(f"Falta '{clave}' en el bloque [{SECCION}] de {config}.")
    archivo = config.resolve().parent / seccion["service_account_file"].strip()
    return archivo, seccion["usuario"].strip()


def resumir(notas: list[dict], mostrar_titulos: bool = False) -> list[str]:
    """Resumen de las notas. Sin `mostrar_titulos` no aparece ningún texto de las notas."""
    activas = [n for n in notas if not n.get("trashed")]
    con_albaran = sum(1 for n in activas if (n.get("title") or "").strip().lower().startswith("albar"))
    lineas = [
        f"Notas encontradas (sin papelera): {len(activas)}",
        f"Con título que empieza por 'Albarán': {con_albaran}",
    ]
    if mostrar_titulos:
        for n in activas[:10]:
            lineas.append(f"  - {n.get('title') or '(sin título)'}")
    return lineas


def obtener_credenciales(archivo: Path, usuario: str):
    """Credenciales de la cuenta de servicio actuando como `usuario` (delegación en todo el dominio)."""
    from google.oauth2 import service_account

    return service_account.Credentials.from_service_account_file(
        str(archivo), scopes=[AMBITO], subject=usuario
    )


def listar_notas(creds) -> list[dict]:
    from googleapiclient.discovery import build

    servicio = build("keep", "v1", credentials=creds, static_discovery=False)
    notas: list[dict] = []
    pagina = None
    for _ in range(MAX_PAGINAS):
        # num_retries: reintenta solo ante cortes de red pasajeros (p. ej. errores SSL), con espera creciente.
        resp = servicio.notes().list(pageSize=100, pageToken=pagina).execute(num_retries=REINTENTOS)
        notas.extend(resp.get("notes", []))
        pagina = resp.get("nextPageToken")
        if not pagina:
            break
    return notas


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--config", default="config.ini")
    p.add_argument("--titulos", action="store_true", help="Muestra hasta 10 títulos en pantalla.")
    args = p.parse_args(argv)

    try:
        archivo, usuario = leer_config(Path(args.config))
        if not archivo.exists():
            print(f"No se encuentra el archivo de la cuenta de servicio: {archivo}", file=sys.stderr)
            return 2
    except (FileNotFoundError, KeyError) as e:
        print(e, file=sys.stderr)
        return 2

    try:
        from google.auth.exceptions import RefreshError
        from googleapiclient.errors import HttpError
    except ImportError:
        print("Faltan librerías. Ejecuta: pip install -r requirements.txt", file=sys.stderr)
        return 2

    try:
        notas = listar_notas(obtener_credenciales(archivo, usuario))
    except RefreshError as e:
        # Aquí suelen salir unauthorized_client / invalid_scope: la delegación no está bien autorizada.
        print(f"Google no ha concedido el acceso: {e}", file=sys.stderr)
        print(
            "Posibles causas: la entrada de delegación en la consola de administración no existe, "
            "usa un ID distinto del ID único de la cuenta de servicio, el ámbito está mal escrito, "
            "o el correo de 'usuario' no es de tu dominio.",
            file=sys.stderr,
        )
        return 1
    except HttpError as e:
        estado = e.resp.status
        print(f"Google respondió con error {estado}: {e.reason}", file=sys.stderr)
        if estado in (400, 403, 404):
            print(
                "Posible causa: la API de Keep no está habilitada en el proyecto o no está "
                "disponible para esta edición de Workspace.",
                file=sys.stderr,
            )
        return 1

    print("\n".join(resumir(notas, args.titulos)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
