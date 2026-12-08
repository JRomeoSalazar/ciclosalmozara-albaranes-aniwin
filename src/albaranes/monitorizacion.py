"""Aviso de errores a Sentry (opcional), SIN datos de clientes.

Solo se activa si en config.ini hay una sección [sentry] con `dsn` rellenado. Si está vacía, o la
librería `sentry-sdk` no está instalada, el programa funciona igual que siempre.

Qué se envía: el tipo de error (p. ej. `KeyError`), en qué archivo y línea del programa ocurrió y la
plantilla de los mensajes de log de nivel ERROR (p. ej. "No se ha procesado nada: %s"), sin rellenar.
Qué NO se envía (regla 2 de CLAUDE.md): el texto del error, los valores de las variables, los
parámetros de los mensajes de log ni el historial de mensajes anteriores (breadcrumbs). Ahí pueden
aparecer nombres de clientes, matrículas o números de albarán.

Prueba de conexión (envía un error de prueba y termina):
    python -m albaranes.monitorizacion
"""

from __future__ import annotations

import argparse
import configparser
import logging
import sys
from typing import Any

log = logging.getLogger(__name__)

SECCION = "sentry"
OCULTO = "[oculto]"


def limpiar_evento(evento: dict[str, Any], _hint: dict[str, Any] | None = None) -> dict[str, Any]:
    """Quita del evento todo lo que pueda contener datos de clientes antes de enviarlo."""
    for excepcion in (evento.get("exception") or {}).get("values") or []:
        if excepcion.get("value"):
            excepcion["value"] = OCULTO
        for marco in (excepcion.get("stacktrace") or {}).get("frames") or []:
            marco.pop("vars", None)
    for hilo in (evento.get("threads") or {}).get("values") or []:
        for marco in (hilo.get("stacktrace") or {}).get("frames") or []:
            marco.pop("vars", None)
    logentry = evento.get("logentry")
    if logentry:
        # Se conserva la plantilla ("No se pudo deshacer: %s"); los valores van en params/formatted.
        logentry.pop("params", None)
        logentry.pop("formatted", None)
    if isinstance(evento.get("message"), str):
        evento["message"] = OCULTO
    for clave in ("breadcrumbs", "extra", "user", "request"):
        evento.pop(clave, None)
    return evento


def iniciar_sentry(cfg: configparser.ConfigParser) -> bool:
    """Activa Sentry si hay DSN en config.ini. Devuelve True si queda activado."""
    dsn = cfg.get(SECCION, "dsn", fallback="").strip()
    if not dsn:
        return False
    try:
        import sentry_sdk
        from sentry_sdk.integrations.logging import LoggingIntegration
    except ImportError:
        log.warning("Hay DSN de Sentry en config.ini pero falta la librería: pip install -r requirements.txt")
        return False
    sentry_sdk.init(
        dsn=dsn,
        environment=cfg.get(SECCION, "entorno", fallback="produccion").strip() or "produccion",
        max_breadcrumbs=0,
        data_collection={"user_info": False, "stack_frame_variables": False},
        # Los log.error del programa también llegan a Sentry (con el filtro de limpiar_evento).
        integrations=[LoggingIntegration(level=None, event_level=logging.ERROR, breadcrumb_level=None)],
        before_send=limpiar_evento,
    )
    return True


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Envía un error de prueba a Sentry para comprobar la conexión.")
    p.add_argument("--config", default="config.ini")
    args = p.parse_args(argv)
    cfg = configparser.ConfigParser(interpolation=None)
    if not cfg.read(args.config, encoding="utf-8"):
        print(f"No se encuentra {args.config}. Copia config.example.ini a config.ini.", file=sys.stderr)
        return 2
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    if not iniciar_sentry(cfg):
        print("Sentry no está activado: rellena [sentry] dsn en config.ini.", file=sys.stderr)
        return 1
    import sentry_sdk

    try:
        1 / 0  # error provocado a propósito para la prueba
    except ZeroDivisionError:
        sentry_sdk.capture_exception()
    sentry_sdk.flush()
    print("Error de prueba enviado. Debe aparecer en Sentry como ZeroDivisionError.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
