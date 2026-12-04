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

Modo resumen (todas las notas de albarán, solo estadísticas):
    python -m albaranes.keep_formato --resumen
Cuenta cuántas notas hay, qué títulos de sección se repiten, cuántas notas no tienen alguna sección,
cuántos elementos llevan palabras en MAYÚSCULAS (posibles códigos de artículo) y cómo viene el campo
Cliente. No muestra el contenido de ninguna nota: solo títulos de sección que se repiten en 2 o más
notas, nombres de campos de la API y números.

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


def clasificar_titulo(titulo: str) -> str | None:
    """Tipo de sección según las palabras del título, sea cual sea la variante que escriba Gemini.

    Devuelve "trabajos" (trabajos y repuestos/recambios), "informe", "recomendaciones" o None.
    """
    t = normalizar(titulo)
    if "recomend" in t:
        return "recomendaciones"
    if "informe" in t or "tecnic" in t:
        return "informe"
    if any(p in t for p in ("trabajo", "recambio", "repuesto", "detalle", "material")):
        return "trabajos"
    return None


def partir_secciones(texto: str) -> tuple[str, list[tuple[str, list[str]]]]:
    """Separa el cuerpo en (cabecera, [(título, [elementos])]).

    Un título es una línea sin viñeta, precedida de una línea en blanco (o del inicio) y seguida
    del primer elemento con viñeta '• '. Un elemento puede ocupar varias líneas: las líneas
    siguientes, sin viñeta y sin línea en blanco de por medio, se unen con un espacio.
    """
    lineas = [l.rstrip() for l in texto.splitlines()]
    n = len(lineas)

    def siguiente_no_vacia(i: int) -> str:
        for j in range(i + 1, n):
            if lineas[j].strip():
                return lineas[j].strip()
        return ""

    cabecera: list[str] = []
    secciones: list[tuple[str, list[str]]] = []
    for i, linea in enumerate(lineas):
        s = linea.strip()
        if not s:
            continue
        anterior_vacia = i == 0 or not lineas[i - 1].strip()
        es_titulo = (
            not s.startswith("•")
            and anterior_vacia
            and siguiente_no_vacia(i).startswith("•")
            and len(s.split()) <= 8
            and not any(c.isdigit() for c in s)
        )
        if es_titulo:
            secciones.append((s.rstrip(":"), []))
        elif not secciones:
            cabecera.append(s)
        elif s.startswith("•"):
            secciones[-1][1].append(s.lstrip("• ").strip())
        elif secciones[-1][1] and lineas[i - 1].strip():
            secciones[-1][1][-1] += " " + s
        else:
            secciones[-1][1].append(s)
    return " ".join(cabecera), secciones


TITULOS_PROTOCOLO = ("Trabajos y recambios", "Informe técnico", "Recomendaciones")


RE_MAYUSCULAS = re.compile(r"\b[A-ZÁÉÍÓÚÑ0-9]{5,}\b")


def resumen_formato(notas: list[dict]) -> str:
    """Estadísticas del formato de varias notas. No incluye el contenido de ninguna."""
    salida = [f"Notas analizadas: {len(notas)}"]
    campos = Counter(k for n in notas for k in n)
    salida.append("Campos que devuelve la API en cada nota: " + ", ".join(f"{k}({v})" for k, v in sorted(campos.items())))

    cuerpos = [texto_de_nota(n) for n in notas]
    partidas = [partir_secciones(c) for c in cuerpos]

    titulos = Counter(t for _c, secs in partidas for t, _e in secs)
    repetidos = {t: v for t, v in titulos.items() if v >= 2}
    ocultos = sum(v for t, v in titulos.items() if t not in repetidos)
    salida.append("Títulos de sección (solo los que aparecen 2 o más veces):")
    for t, v in sorted(repetidos.items(), key=lambda x: -x[1]):
        salida.append(f"  {v:4d} × {t}  [{clasificar_titulo(t) or 'sin clasificar'}]")
    if ocultos:
        salida.append(f"  (otros {ocultos} títulos aparecen una sola vez y no se muestran)")

    tipos = Counter()
    sin_seccion: Counter = Counter()
    for _c, secs in partidas:
        presentes = {clasificar_titulo(t) for t, _e in secs}
        tipos[len(secs)] += 1
        for k in ("trabajos", "informe", "recomendaciones"):
            if k not in presentes:
                sin_seccion[k] += 1
    salida.append("Notas según nº de secciones encontradas: " + ", ".join(f"{k} secciones: {v}" for k, v in sorted(tipos.items())))
    salida.append("Notas a las que les falta: " + ", ".join(f"{k}: {sin_seccion[k]}" for k in ("trabajos", "informe", "recomendaciones")))

    por_tipo: dict[str, list[int]] = {}
    mayus = total = 0
    mas_90 = 0
    for _c, secs in partidas:
        for t, elementos in secs:
            tipo = clasificar_titulo(t) or "sin clasificar"
            por_tipo.setdefault(tipo, []).append(len(elementos))
            for e in elementos:
                total += 1
                if RE_MAYUSCULAS.search(e):
                    mayus += 1
                if len(e) > 90:
                    mas_90 += 1
    for tipo, cuentas in sorted(por_tipo.items()):
        salida.append(f"Elementos por nota en '{tipo}': mín {min(cuentas)}, máx {max(cuentas)}")
    salida.append(f"Elementos con una palabra en MAYÚSCULAS de 5+ caracteres (posible código): {mayus} de {total}")
    salida.append(f"Elementos de más de 90 caracteres una vez unidas sus líneas: {mas_90}")

    formas: Counter = Counter()
    for c, _s in partidas:
        m = re.search(r"Cliente:\s*(.*?)\s*(?:Veh[ií]culo:|$)", c, re.IGNORECASE)
        if not m:
            formas["sin campo Cliente"] += 1
            continue
        valor = m.group(1)
        if valor.startswith("["):
            formas["entre corchetes"] += 1
        elif not valor:
            formas["vacío"] += 1
        else:
            formas[f"texto de {len(valor.split())} palabra(s)"] += 1
    salida.append("Campo Cliente: " + ", ".join(f"{k}: {v}" for k, v in sorted(formas.items())))

    salida.append("Detalle por nota (más reciente primero; sin contenido):")
    for n, (nota, (cab, secs)) in enumerate(zip(notas, partidas), 1):
        fecha = (nota.get("createTime") or "")[:10]
        tipos_nota = [clasificar_titulo(t) or "sin clasificar" for t, _e in secs]
        exactos = [t in TITULOS_PROTOCOLO for t, _e in secs]
        largos = sum(1 for _t, es in secs for e in es if len(e) > 90)
        campos = [c for c in ("Fecha", "Hora", "Albarán", "Cliente", "Vehículo") if re.search(rf"\b{c}:", cab)]
        salida.append(
            f"  Nota {n} (creada {fecha}): secciones {tipos_nota}, títulos exactos del protocolo {exactos}, "
            f"campos de cabecera {campos}, elementos >90: {largos}"
        )
    return "\n".join(salida)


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
    p.add_argument("--resumen", action="store_true", help="estadísticas de todas las notas de albarán")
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

    if args.resumen:
        todas = elegir_notas(notas, len(notas))
        print(f"Notas totales devueltas por la API: {len(notas)} (en papelera: {sum(1 for n in notas if n.get('trashed'))})")
        print(resumen_formato(todas))
        return 0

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
