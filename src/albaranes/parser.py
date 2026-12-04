"""Extracción de datos de una nota de albarán creada por la habilidad `crear-albaran` de Gemini.

Formato esperado (confirmado el 04/12/2026, ver docs/01-hechos-confirmados.md):

    Fecha: DD/MM/AAAA Hora: HH:MM Albarán: NNNN Cliente: Nombre Vehículo: modelo / color / tipo

    Trabajos y recambios
    • concepto [CÓDIGO opcional]

    • concepto largo que sigue
    en la línea siguiente sin viñeta

    Informe técnico
    • ...

    Recomendaciones
    • ...

El parser es tolerante con notas antiguas: acepta '|' entre los campos de la cabecera, "Albarán Nº:"
y las variantes de título de sección ("DETALLE DE TRABAJOS Y RECAMBIOS", "Trabajos y repuestos"...),
porque clasifica cada sección por palabras clave. Lo que no se pueda interpretar lanza `NotaInvalida`
y la nota va a la carpeta de errores (nunca se descarta).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

TIPOS = ("trabajos", "informe", "recomendaciones")

# Campos de la cabecera, en el orden en que los escribe Gemini. "Albarán Nº" también se acepta.
RE_CAMPO = re.compile(r"(Fecha|Hora|Albar[aá]n(?:\s*N[º°o])?|Cliente|Veh[ií]culo)\s*:", re.IGNORECASE)
RE_CODIGO = re.compile(r"\s*\[([^\[\]]+)\]\s*$")


class NotaInvalida(ValueError):
    """La nota no tiene el formato esperado."""


@dataclass
class Elemento:
    """Un concepto de una sección. `codigo` es el código de artículo dictado entre corchetes, si lo hay."""

    texto: str
    codigo: str = ""

    def __str__(self) -> str:
        return f"{self.texto} [{self.codigo}]" if self.codigo else self.texto


@dataclass
class Nota:
    numero: int
    cliente: str = ""
    fecha: str = ""
    hora: str = ""
    vehiculo: str = ""
    trabajos: list[Elemento] = field(default_factory=list)
    informe: list[Elemento] = field(default_factory=list)
    recomendaciones: list[Elemento] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)


def _sin_tildes(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto.lower()) if unicodedata.category(c) != "Mn")


def clasificar_titulo(titulo: str) -> str | None:
    """Tipo de sección según las palabras del título, sea cual sea la variante que escriba Gemini.

    Devuelve "trabajos" (trabajos y repuestos/recambios), "informe", "recomendaciones" o None.
    """
    t = _sin_tildes(titulo)
    if "recomend" in t:
        return "recomendaciones"
    if "informe" in t or "tecnic" in t:
        return "informe"
    if any(p in t for p in ("trabajo", "recambio", "repuesto", "detalle", "material")):
        return "trabajos"
    return None


def es_continuacion(anterior: str, siguiente: str) -> bool:
    """True si `siguiente` parece la continuación de una frase cortada en `anterior`.

    En notas antiguas, Gemini partía una frase larga en dos viñetas ("• … colocación de" y
    "• terminales de …"). Se considera continuación si la anterior no acaba en signo de cierre
    (. : ; ! ? ") y la siguiente empieza en minúscula.
    """
    return bool(anterior) and bool(siguiente) and anterior[-1] not in '.:;!?")' and siguiente[0].islower()


def separar_titulos_en_linea(texto: str) -> str:
    """Pone en su propia línea un título de sección escrito en la misma línea que la primera viñeta.

    Gemini a veces escribe "Trabajos y recambios • Cambio de cadena" en una sola línea (visto el
    04/12/2026). Se convierte en "Trabajos y recambios" + "• Cambio de cadena", con una línea en
    blanco delante del título para que `partir_secciones` lo reconozca.
    """
    salida: list[str] = []
    for linea in texto.splitlines():
        antes, vineta, despues = linea.partition("•")
        titulo = antes.strip()
        if (
            vineta
            and titulo
            and len(titulo.split()) <= 8
            and not any(c.isdigit() for c in titulo)
            and clasificar_titulo(titulo)
        ):
            salida += ["", titulo, "• " + despues.strip()]
        else:
            salida.append(linea)
    return "\n".join(salida)


def partir_secciones(texto: str) -> tuple[str, list[tuple[str, list[str]]]]:
    """Separa el cuerpo en (cabecera, [(título, [elementos])]).

    Un título es una línea sin viñeta, precedida de una línea en blanco (o del inicio) y seguida
    del primer elemento con viñeta '• '. Un elemento puede ocupar varias líneas: las líneas
    siguientes, sin viñeta y sin línea en blanco de por medio, se unen con un espacio. También se
    une una viñeta que continúa una frase cortada (ver `es_continuacion`).
    """
    lineas = [l.rstrip() for l in separar_titulos_en_linea(texto).splitlines()]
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
            texto_item = s.lstrip("• ").strip()
            previos = secciones[-1][1]
            if previos and es_continuacion(previos[-1], texto_item):
                previos[-1] += " " + texto_item
            else:
                previos.append(texto_item)
        elif secciones[-1][1] and lineas[i - 1].strip():
            secciones[-1][1][-1] += " " + s
        else:
            secciones[-1][1].append(s)
    return " ".join(cabecera), secciones


def leer_cabecera(cabecera: str) -> dict[str, str]:
    """Campos de la cabecera: {"fecha", "hora", "albaran", "cliente", "vehiculo"} (los que haya).

    El valor de cada campo es el texto hasta el siguiente campo. Se quitan los '|' de notas antiguas.
    """
    marcas = list(RE_CAMPO.finditer(cabecera))
    campos: dict[str, str] = {}
    for k, m in enumerate(marcas):
        fin = marcas[k + 1].start() if k + 1 < len(marcas) else len(cabecera)
        clave = _sin_tildes(m.group(1)).split()[0].replace("nº", "")
        clave = {"albaran": "albaran", "vehiculo": "vehiculo"}.get(clave, clave)
        campos.setdefault(clave, cabecera[m.end():fin].strip(" |"))
    return campos


def _elemento(texto: str) -> Elemento:
    m = RE_CODIGO.search(texto)
    if m:
        return Elemento(texto[: m.start()].strip(), m.group(1).strip())
    return Elemento(texto.strip())


RE_NUMERO_TITULO = re.compile(r"Albar[aá]n\s*(?:N[º°o]\s*)?:?\s*(\d+)", re.IGNORECASE)


def interpretar(texto: str, titulo: str = "") -> Nota:
    """Convierte el cuerpo de una nota en una `Nota`. `titulo` es el título de la nota de Keep.

    Lanza `NotaInvalida` si falta el nº de albarán, si no es un número, si no coincide con el del
    título o si no hay sección de trabajos y recambios. Lo dudoso pero aprovechable se anota en `avisos` para que lo revise el usuario B.
    """
    cabecera, secciones = partir_secciones(texto)
    campos = leer_cabecera(cabecera)

    valor = campos.get("albaran", "")
    if not valor:
        raise NotaInvalida("No se encuentra el número de albarán en la cabecera.")
    if not valor.isdigit():
        raise NotaInvalida(f"El número de albarán no es un número: {valor!r}.")

    m = RE_NUMERO_TITULO.search(titulo)
    if m and int(m.group(1)) != int(valor):
        raise NotaInvalida(
            f"El título de la nota dice albarán {m.group(1)} y la cabecera dice {valor}: "
            "corrige la nota en Keep (se volverá a leer al guardarla)."
        )

    nota = Nota(
        numero=int(valor),
        cliente=campos.get("cliente", "").strip("[] "),
        fecha=campos.get("fecha", ""),
        hora=campos.get("hora", ""),
        vehiculo=campos.get("vehiculo", ""),
    )

    vistos: set[str] = set()
    for titulo, elementos in secciones:
        tipo = clasificar_titulo(titulo)
        if tipo is None:
            nota.avisos.append(f"Sección no reconocida: {titulo!r}. No se ha pasado.")
            continue
        if tipo in vistos:
            nota.avisos.append(f"Sección repetida ({tipo}): se han unido sus elementos.")
        vistos.add(tipo)
        getattr(nota, tipo).extend(_elemento(e) for e in elementos if e.strip())

    if not nota.trabajos:
        raise NotaInvalida("No hay sección de trabajos y recambios.")
    for tipo in ("informe", "recomendaciones"):
        if not getattr(nota, tipo):
            nota.avisos.append(f"No hay sección de {'informe técnico' if tipo == 'informe' else tipo}.")
    if not nota.cliente:
        nota.avisos.append("Falta el cliente en la cabecera (el albarán ya lo tiene en Aniwin).")
    return nota
