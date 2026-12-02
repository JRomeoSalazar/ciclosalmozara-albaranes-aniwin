"""Prueba mínima de la API de Google Keep (SOLO LECTURA).

Uso, desde la carpeta del proyecto:
    python -m albaranes.keep_prueba             # resumen, sin mostrar títulos
    python -m albaranes.keep_prueba --titulos   # muestra los títulos en TU pantalla

Qué hace:
  1. Lee en config.ini las rutas de credentials/client_secret.json y credentials/token.json.
  2. Inicia sesión con OAuth. La primera vez abre el navegador: inicia sesión con la cuenta
     Starter y acepta el permiso de solo lectura. Después guarda token.json y no vuelve a preguntar.
  3. Lista las notas de Keep. No crea, modifica ni borra nada.

Por privacidad, por defecto NO se muestran los títulos (pueden llevar nombres de clientes).
"""

from __future__ import annotations

import argparse
import configparser
import sys
from pathlib import Path

AMBITO = "https://www.googleapis.com/auth/keep.readonly"
SECCION = "google-keep-oauth"
MAX_PAGINAS = 3


def leer_rutas(config: Path) -> tuple[Path, Path]:
    """Devuelve (client_secret, token) a partir de config.ini. Rutas relativas a la carpeta de config.ini."""
    cfg = configparser.ConfigParser(interpolation=None)
    if not cfg.read(config, encoding="utf-8"):
        raise FileNotFoundError(f"No se encuentra {config}. Copia config.example.ini a config.ini.")
    if SECCION not in cfg:
        raise KeyError(f"Falta el bloque [{SECCION}] en {config}.")
    base = config.resolve().parent
    secreto = base / cfg[SECCION]["client_secret_file"]
    token = base / cfg[SECCION].get("token_file", "credentials/token.json")
    return secreto, token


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


def obtener_credenciales(secreto: Path, token: Path):
    """Inicia sesión con OAuth y guarda el token. Importa las librerías de Google solo aquí."""
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow

    creds = Credentials.from_authorized_user_file(str(token), [AMBITO]) if token.exists() else None
    if creds and creds.valid:
        return creds
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    else:
        flujo = InstalledAppFlow.from_client_secrets_file(str(secreto), [AMBITO])
        creds = flujo.run_local_server(port=0)
    token.parent.mkdir(parents=True, exist_ok=True)
    token.write_text(creds.to_json(), encoding="utf-8")
    return creds


def listar_notas(creds) -> list[dict]:
    from googleapiclient.discovery import build

    servicio = build("keep", "v1", credentials=creds, static_discovery=False)
    notas: list[dict] = []
    pagina = None
    for _ in range(MAX_PAGINAS):
        resp = servicio.notes().list(pageSize=100, pageToken=pagina).execute()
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
        secreto, token = leer_rutas(Path(args.config))
        if not secreto.exists():
            print(f"No se encuentra el archivo de credenciales: {secreto}", file=sys.stderr)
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
        notas = listar_notas(obtener_credenciales(secreto, token))
    except HttpError as e:
        estado = e.resp.status
        print(f"Google respondió con error {estado}: {e.reason}", file=sys.stderr)
        if estado == 403:
            print("Posible causa: falta el ámbito keep.readonly (paso 5) o la API no está disponible en esta edición.", file=sys.stderr)
        elif estado in (400, 404):
            print("Posible causa: la API de Keep no está habilitada o no está disponible para esta cuenta.", file=sys.stderr)
        return 1
    except RefreshError as e:
        print(f"No se pudo renovar el permiso: {e}. Borra credentials/token.json y vuelve a iniciar sesión.", file=sys.stderr)
        return 1

    print("\n".join(resumir(notas, args.titulos)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
