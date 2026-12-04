"""Escritura en Aniwin: SOLO añade líneas de TEXTO al final de un albarán PENDIENTE.

Por qué solo esto (comprobado el 04/12/2026 comparando copias del .MDB, ver docs/07-escritura-aniwin.md):
  - Cuando el usuario B añade en Aniwin una línea de texto (sin código, cantidad 0), Aniwin solo
    añade una fila en `lialcl` con todos los demás campos vacíos o a 0. No toca totales ni stock.
  - Cuando B pone después el código de artículo en esa línea, Aniwin recalcula él mismo precio,
    totales, stock y riesgo del cliente (5 tablas). Por eso el programa nunca escribe artículos.

Qué NO hace nunca este módulo: modificar o borrar líneas que no haya escrito él, tocar la cabecera
(`caalcl`), escribir en albaranes facturados o escribir códigos, cantidades o precios.

Las funciones reciben un cursor ya abierto. Quien llama se encarga de las condiciones previas:
Aniwin cerrado, copia de seguridad hecha y `permitir_escritura = si` en config.ini (ver main.py).
"""

from __future__ import annotations

from dataclasses import dataclass

# Valores que pone Aniwin en una línea de texto, copiados de la comparación real. NULL = None.
VALORES_LINEA_TEXTO: dict[str, object] = {
    "lal_cod": "", "lal_alm": "", "lal_unimed": "", "lal_cant": 0.0, "lal_precio": 0.0, "lal_dto": 0.0,
    "lal_comisi": 0.0, "lal_cant1": 0.0, "lal_cant2": 0.0, "lal_cant3": 0.0, "lal_dto1": 0.0,
    "lal_dto2": 0.0, "lal_marca": None, "lal_seriep": "", "lal_pedido": 0, "lal_cant4": 0.0,
    "lal_lineap": 0, "lal_marcand": "", "lal_iva": 0.0, "lal_precom": 0.0, "lal_margen": 0.0,
    "lal_imargen": 0.0, "lal_observ": "", "lal_observ2": "", "lal_nlote": "", "lal_cantpr": 0.0,
    "lal_bultos": 0, "lal_dtoneto": 0.0, "lal_observ3": "", "lal_mfactu": "", "lal_observ4": "",
    "lal_serieh": None, "lal_nroh": None,
}
MAX_DESCRIPCION = 100  # tamaño del campo lal_des


class NoSePuedeEscribir(RuntimeError):
    """El albarán no cumple las condiciones para añadirle líneas."""


@dataclass(frozen=True)
class Escritura:
    serie: str
    numero: int
    primera_linea: int
    ultima_linea: int


def _cabecera(cursor, serie: str, numero: int):
    return cursor.execute(
        "SELECT cal_marca, cal_nrof, cal_repre FROM caalcl WHERE cal_serie = ? AND cal_nro = ?",
        (serie, numero),
    ).fetchone()


def anadir_lineas(cursor, serie: str, numero: int, lineas: list[str]) -> Escritura:
    """Añade `lineas` como líneas de texto detrás de la última línea del albarán.

    No confirma la transacción (commit): lo hace quien llama, para poder deshacerlo todo si algo falla.
    Lanza `NoSePuedeEscribir` si el albarán no existe, no está pendiente o una línea es demasiado larga.
    """
    if not lineas:
        raise NoSePuedeEscribir("No hay líneas que escribir.")
    largas = [l for l in lineas if len(l) > MAX_DESCRIPCION]
    if largas:
        raise NoSePuedeEscribir(f"Hay {len(largas)} línea(s) de más de {MAX_DESCRIPCION} caracteres.")

    cab = _cabecera(cursor, serie, numero)
    if cab is None:
        raise NoSePuedeEscribir(f"El albarán {serie} {numero} no existe.")
    marca, nrof, repre = (cab[0] or "").strip(), int(cab[1] or 0), int(cab[2] or 0)
    if marca != "P" or nrof:
        raise NoSePuedeEscribir(f"El albarán {serie} {numero} no está pendiente (marca={marca!r}, factura={nrof}).")

    ultima = cursor.execute(
        "SELECT MAX(lal_linea) FROM lialcl WHERE lal_serie = ? AND lal_nro = ?", (serie, numero)
    ).fetchone()[0]
    siguiente = int(ultima or 0) + 1

    columnas = ["lal_serie", "lal_nro", "lal_linea", "lal_des", "lal_repre", *VALORES_LINEA_TEXTO]
    sql = f"INSERT INTO lialcl ({', '.join(columnas)}) VALUES ({', '.join('?' * len(columnas))})"
    for k, texto in enumerate(lineas):
        # lal_repre: Aniwin pone el representante de la cabecera (visto en las comparaciones).
        cursor.execute(sql, (serie, numero, siguiente + k, texto, repre, *VALORES_LINEA_TEXTO.values()))
    return Escritura(serie, numero, siguiente, siguiente + len(lineas) - 1)


def deshacer(cursor, escritura: Escritura, lineas: list[str]) -> tuple[int, int]:
    """Borra las líneas que escribió el programa SI SIGUEN SIENDO las mismas líneas de texto.

    Una línea que B ya ha convertido en artículo (tiene código) o cuyo texto ha cambiado no se toca.
    Devuelve (borradas, conservadas). No hace commit.
    """
    borradas = conservadas = 0
    for k, texto in enumerate(lineas):
        n = escritura.primera_linea + k
        fila = cursor.execute(
            "SELECT lal_cod, lal_des FROM lialcl WHERE lal_serie = ? AND lal_nro = ? AND lal_linea = ?",
            (escritura.serie, escritura.numero, n),
        ).fetchone()
        if fila and not (fila[0] or "").strip() and (fila[1] or "") == texto:
            cursor.execute(
                "DELETE FROM lialcl WHERE lal_serie = ? AND lal_nro = ? AND lal_linea = ?",
                (escritura.serie, escritura.numero, n),
            )
            borradas += 1
        else:
            conservadas += 1
    return borradas, conservadas
