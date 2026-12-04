"""Lectura de Aniwin (SOLO LECTURA): estado de un albarán.

Este módulo nunca escribe en la base de datos. Las funciones de consulta reciben un cursor de
pyodbc ya abierto en modo solo lectura (ver `esquema_access.py` y `diagnostico_estado.py`).

Reglas confirmadas con la base de datos real (ver docs/01-hechos-confirmados.md):
  - `caalcl.cal_marca = 'P'` es Pendiente; `'F'` es Facturado.
  - Que el albarán esté impreso no cambia su estado.

No se buscan clientes ni artículos (decidido el 04/12/2026): el albarán ya tiene el cliente en
Aniwin y el usuario B pone a mano la referencia de cada artículo a partir de lo dictado.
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


# ----------------------------------------------------------------------------- utilidades


def normalizar(texto: str | None) -> str:
    """Minúsculas, sin tildes y con espacios simples: 'Félix  ÁLVAREZ' -> 'felix alvarez'."""
    descompuesto = unicodedata.normalize("NFKD", texto or "")
    sin_tildes = "".join(c for c in descompuesto if not unicodedata.combining(c))
    return " ".join(sin_tildes.casefold().split())
