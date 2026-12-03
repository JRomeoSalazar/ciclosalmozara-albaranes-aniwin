"""Muestra el FORMATO de las últimas notas de albarán de Keep, ocultando su contenido.

Uso, desde la carpeta del proyecto (necesita la cuenta de servicio ya configurada):
    python -m albaranes.keep_formato              # las 3 últimas notas que empiezan por "Albarán"
    python -m albaranes.keep_formato --cuantas 5

Para qué sirve: ver cómo está escrita una nota (etiquetas, secciones, longitud de las líneas) sin que
aparezcan nombres de clientes ni datos reales, y poder compartir el resultado.

Cómo oculta: cada letra pasa a 'x' (o 'X' si era mayúscula) y cada cifra a '9'. Se conservan los
signos de puntuación, los saltos de línea y las ETIQUETAS, que son textos de hasta 3 palabras seguidos
de dos puntos, al principio de línea o tras '|' ("Repuestos:", "Albarán Nº:"). Una etiqueta solo se
conserva si es una de las conocidas (Repuestos, Trabajos realizados, Recomendaciones, Fecha, Hora,
Cliente, Vehículo...) o si se repite en al menos 2 de las notas mostradas. Cualquier otro texto, como
un nombre antes de dos puntos, se oculta. Al final se listan las etiquetas conservadas para revisarlas.

Solo lee (ámbito keep.readonly). No crea, modifica ni borra notas.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from collections import Counter

from .aniwin_lectura import normalizar
from .keep_prueba import leer_config, listar_notas, obtener_credenciales

RE_ETIQUETA = re.compile(r"(^|\|[ \t]*)([^\W\d_][^\n:|]{0,28}):", re.MULTILINE)


ETIQUETAS_CONOCIDAS = frozenset(
    normalizar(e)
    for e in (
        "Albarán", "Albarán Nº", "Fecha", "Hora", "Cliente", "Vehículo", "Repuestos", "Materiales",
        "Trabajos realizados", "Trabajos", "Mano de obra", "Recomendaciones", "Observaciones", "Notas",
        "Informe técnico",
    )
)


def _etiquetas_en(texto: str) -> list[tuple[int, int, str]]:
    """(inicio, fin, etiqueta normalizada) de cada etiqueta posible del texto (hasta 3 palabras)."""
    return [
        (m.start(2), m.end(2), normalizar(m.group(2)))
        for m in RE_ETIQUETA.finditer(texto)
        if len(m.group(2).split()) <= 3
    ]


def etiquetas_repetidas(textos: list[str]) -> set[str]:
    """Etiquetas (normalizadas) que aparecen en al menos 2 de los textos."""
    cuenta: Counter = Counter()
    for texto in textos:
        cuenta.update({e for _a, _b, e in _etiquetas_en(texto)})
    return {e for e, n in cuenta.items() if n >= 2}


def enmascarar(texto: str, validas: set[str] | frozenset[str] = ETIQUETAS_CONOCIDAS) -> str:
    """Letras a 'x'/'X' y cifras a '9', conservando puntuación, saltos de línea y etiquetas válidas."""
    protegidos = [(a, b) for a, b, e in _etiquetas_en(texto) if e in validas]
    salida = []
    for i, c in enumerate(texto):
        if any(a <= i < b for a, b in protegidos):
            salida.append(c)
        elif c.isdigit():
            salida.append("9")
        elif c.isalpha():
            salida.append("X" if c.isupper() else "x")
        else:
            salida.append(c)
    return "".join(salida)


def texto_de_nota(nota: dict) -> str:
    """Cuerpo de una nota de Keep como texto, tanto si es texto libre como una lista."""
    cuerpo = nota.get("body") or {}
    if "text" in cuerpo:
        return (cuerpo["text"] or {}).get("text", "") or ""
    lineas: list[str] = []

    def recorrer(items, nivel=0):
        for item in items or []:
            marca = "[x]" if item.get("checked") else "[ ]"
            texto = ((item.get("text") or {}).get("text", "")) or ""
            lineas.append(f"{'    ' * nivel}{marca} {texto}")
            recorrer(item.get("childListItems"), nivel + 1)

    recorrer((cuerpo.get("list") or {}).get("listItems"))
    return "\n".join(lineas)


def elegir_notas(notas: list[dict], cuantas: int) -> list[dict]:
    """Las últimas `cuantas` notas activas cuyo título empieza por 'Albarán', más recientes primero."""
    candidatas = [
        n for n in notas
        if not n.get("trashed") and (n.get("title") or "").strip().lower().startswith("albar")
    ]
    candidatas.sort(key=lambda n: n.get("updateTime") or n.get("createTime") or "", reverse=True)
    return candidatas[:cuantas]


def describir(nota: dict, validas: set[str] | frozenset[str] = ETIQUETAS_CONOCIDAS) -> str:
    cuerpo = texto_de_nota(nota)
    longitudes = [len(linea) for linea in cuerpo.splitlines()]
    tipo = "lista" if "list" in (nota.get("body") or {}) else "texto"
    return "\n".join([
        f"Título (enmascarado): {enmascarar(nota.get('title') or '', validas)}",
        f"Tipo: {tipo}   Líneas: {len(longitudes)}   Longitud de cada línea: {longitudes}",
        "--- cuerpo (enmascarado) ---",
        enmascarar(cuerpo, validas),
        "--- fin ---",
    ])


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--config", default="config.ini")
    p.add_argument("--cuantas", type=int, default=3)
    args = p.parse_args(argv)

    try:
        archivo, usuario = leer_config(Path(args.config))
        if not archivo.exists():
            print(f"No se encuentra el archivo de la cuenta de servicio: {archivo}", file=sys.stderr)
            return 2
        notas = listar_notas(obtener_credenciales(archivo, usuario))
    except (FileNotFoundError, KeyError) as e:
        print(e, file=sys.stderr)
        return 2
    except Exception as e:  # errores de Google: se explican en keep_prueba; aquí solo se informa
        print(f"No se pudieron leer las notas: {type(e).__name__}: {e}", file=sys.stderr)
        return 1

    elegidas = elegir_notas(notas, args.cuantas)
    if not elegidas:
        print("No hay notas cuyo título empiece por 'Albarán'.")
        return 0
    textos = [(n.get("title") or "") + "\n" + texto_de_nota(n) for n in elegidas]
    validas = ETIQUETAS_CONOCIDAS | etiquetas_repetidas(textos)
    print("Contenido ocultado. Revísalo antes de compartirlo.\n")
    for n, nota in enumerate(elegidas, 1):
        print(f"===== Nota {n} de {len(elegidas)} =====")
        print(describir(nota, validas))
        print()
    conservadas = sorted({e for t in textos for _a, _b, e in _etiquetas_en(t) if e in validas})
    print(f"Etiquetas conservadas (revísalas): {conservadas}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
