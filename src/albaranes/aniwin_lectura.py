"""Lectura de Aniwin (SOLO LECTURA): estado de un albarán y búsqueda de clientes y artículos.

Este módulo nunca escribe en la base de datos. Las funciones de consulta reciben un cursor de
pyodbc ya abierto en modo solo lectura (ver `esquema_access.py` y `diagnostico_estado.py`).

Reglas confirmadas con la base de datos real (ver docs/01-hechos-confirmados.md):
  - `caalcl.cal_marca = 'P'` es Pendiente; `'F'` es Facturado.
  - Que el albarán esté impreso no cambia su estado.

El emparejamiento de nombres se hace en Python, no con LIKE en la consulta: así se ignoran tildes
y mayúsculas ("Félix" y "FELIX" coinciden) y se controlan los casos ambiguos.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass

MARCA_PENDIENTE = "P"
MARCA_FACTURADO = "F"


# ----------------------------------------------------------------------------- estado del albarán


@dataclass(frozen=True)
class EstadoAlbaran:
    existe: bool
    marca: str = ""
    nro_factura: int = 0

    @property
    def descripcion(self) -> str:
        if not self.existe:
            return "no existe"
        if self.marca == MARCA_PENDIENTE and not self.nro_factura:
            return "pendiente"
        if self.marca == MARCA_FACTURADO and self.nro_factura:
            return "facturado"
        return f"revisar (marca={self.marca!r}, nº de factura={self.nro_factura or 'ninguno'})"

    @property
    def editable(self) -> bool:
        """Solo un albarán claramente pendiente se considera editable."""
        return self.descripcion == "pendiente"


def serie_del_anio(anio: int) -> str:
    """Serie de albaranes de un año: "A" + (año - 2020). 2026 -> "A6", 2027 -> "A7"."""
    return f"A{anio - 2020}"


def estado_albaran(cursor, serie: str, numero: int) -> EstadoAlbaran:
    """Estado de un albarán. Lee solo `cal_marca` y `cal_nrof`."""
    fila = cursor.execute(
        "SELECT cal_marca, cal_nrof FROM caalcl WHERE cal_serie = ? AND cal_nro = ?", serie, numero
    ).fetchone()
    if fila is None:
        return EstadoAlbaran(existe=False)
    return EstadoAlbaran(existe=True, marca=(fila[0] or "").strip(), nro_factura=int(fila[1] or 0))


# ----------------------------------------------------------------------------- emparejamiento de nombres


def normalizar(texto: str | None) -> str:
    """Minúsculas, sin tildes y con espacios simples: 'Félix  ÁLVAREZ' -> 'felix alvarez'."""
    descompuesto = unicodedata.normalize("NFKD", texto or "")
    sin_tildes = "".join(c for c in descompuesto if not unicodedata.combining(c))
    return " ".join(sin_tildes.casefold().split())


@dataclass(frozen=True)
class Candidato:
    codigo: str
    texto: str
    puntuacion: int  # 3 = idéntico, 2 = empieza por, 1 = contiene todas las palabras


def buscar(consulta: str, registros: list[tuple[str, str]]) -> list[Candidato]:
    """Busca `consulta` entre `registros` (código, texto). Devuelve los candidatos, mejores primero.

    Un mismo código puede aparecer varias veces (por ejemplo, razón social y nombre comercial):
    se conserva la mejor puntuación de cada código.
    """
    q = normalizar(consulta)
    if not q:
        return []
    palabras = q.split()
    mejores: dict[str, Candidato] = {}
    for codigo, texto in registros:
        t = normalizar(texto)
        if t == q:
            puntos = 3
        elif t.startswith(q):
            puntos = 2
        elif all(p in t for p in palabras):
            puntos = 1
        else:
            continue
        actual = mejores.get(codigo)
        if actual is None or puntos > actual.puntuacion:
            mejores[codigo] = Candidato(codigo, (texto or "").strip(), puntos)
    return sorted(mejores.values(), key=lambda c: (-c.puntuacion, c.texto, c.codigo))


@dataclass(frozen=True)
class Resolucion:
    """Resultado de decidir entre candidatos. Nunca se adivina: ante la duda, `estado` es 'revisar'."""

    estado: str  # 'unico' | 'revisar' | 'ninguno'
    candidatos: tuple[Candidato, ...] = ()

    @property
    def elegido(self) -> Candidato | None:
        return self.candidatos[0] if self.estado == "unico" else None


def resolver(candidatos: list[Candidato]) -> Resolucion:
    """'unico' solo si hay exactamente un candidato con la mejor puntuación; si no, 'revisar'."""
    if not candidatos:
        return Resolucion("ninguno")
    mejor = candidatos[0].puntuacion
    primeros = [c for c in candidatos if c.puntuacion == mejor]
    if len(primeros) == 1:
        return Resolucion("unico", (primeros[0],))
    return Resolucion("revisar", tuple(candidatos[:10]))


# ----------------------------------------------------------------------------- carga desde Aniwin


def cargar_clientes(cursor) -> list[tuple[str, str]]:
    """(código, texto) de cada cliente: una entrada por razón social y otra por nombre comercial."""
    registros: list[tuple[str, str]] = []
    for codigo, razon, comercial in cursor.execute("SELECT cli_cod, cli_rsocial, cli_nomcom FROM cliente"):
        codigo = (codigo or "").strip()
        for texto in (razon, comercial):
            if texto and texto.strip():
                registros.append((codigo, texto))
    return registros


def cargar_articulos(cursor) -> list[tuple[str, str]]:
    """(código, descripción) de cada artículo."""
    return [
        ((codigo or "").strip(), descripcion)
        for codigo, descripcion in cursor.execute("SELECT art_cod, art_des FROM articu")
        if descripcion and descripcion.strip()
    ]
