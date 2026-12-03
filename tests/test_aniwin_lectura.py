from albaranes.aniwin_lectura import (
    EstadoAlbaran,
    buscar,
    cargar_articulos,
    cargar_clientes,
    estado_albaran,
    normalizar,
    resolver,
    serie_del_anio,
)


class CursorFalso:
    """Imita el cursor de pyodbc con datos inventados."""

    def __init__(self, filas):
        self.filas = filas
        self.consultas: list[tuple] = []

    def execute(self, consulta, *parametros):
        self.consultas.append((consulta, parametros))
        return self

    def fetchone(self):
        return self.filas[0] if self.filas else None

    def __iter__(self):
        return iter(self.filas)


# ------------------------------------------------------------------ estado


def test_estado_pendiente():
    cursor = CursorFalso([("P", 0)])
    estado = estado_albaran(cursor, "A6", 1)
    assert estado.descripcion == "pendiente" and estado.editable
    assert cursor.consultas[0][1] == ("A6", 1)
    assert cursor.consultas[0][0].lstrip().upper().startswith("SELECT")


def test_estado_facturado_no_es_editable():
    estado = estado_albaran(CursorFalso([("F", 507)]), "A6", 2)
    assert estado.descripcion == "facturado" and not estado.editable


def test_albaran_inexistente():
    estado = estado_albaran(CursorFalso([]), "A6", 999)
    assert estado == EstadoAlbaran(existe=False)
    assert estado.descripcion == "no existe" and not estado.editable


def test_marca_facturada_sin_numero_de_factura_se_revisa():
    estado = estado_albaran(CursorFalso([("F", None)]), "A6", 3)
    assert estado.descripcion.startswith("revisar") and not estado.editable


def test_pendiente_con_factura_se_revisa():
    assert not EstadoAlbaran(existe=True, marca="P", nro_factura=10).editable


# ------------------------------------------------------------------ nombres


def test_normalizar_quita_tildes_y_mayusculas():
    assert normalizar("  Félix   ÁLVAREZ ") == "felix alvarez"
    assert normalizar(None) == ""


CLIENTES = [
    ("C1", "FELIX PEREZ GOMEZ"),
    ("C1", "Taller Félix"),
    ("C2", "FELIX RUIZ"),
    ("C3", "MARIA LOPEZ"),
]


def test_busca_ignorando_tildes_y_mayusculas():
    candidatos = buscar("Félix Pérez", CLIENTES)
    assert [c.codigo for c in candidatos] == ["C1"]


def test_un_codigo_aparece_una_sola_vez_con_su_mejor_puntuacion():
    candidatos = buscar("felix", CLIENTES)
    codigos = [c.codigo for c in candidatos]
    assert sorted(codigos) == ["C1", "C2"]


def test_coincidencia_exacta_gana_a_parcial():
    candidatos = buscar("Taller Félix", CLIENTES)
    assert candidatos[0].codigo == "C1" and candidatos[0].puntuacion == 3


def test_resolver_unico():
    r = resolver(buscar("maria lopez", CLIENTES))
    assert r.estado == "unico" and r.elegido.codigo == "C3"


def test_resolver_ambiguo_pide_revision_y_no_elige():
    r = resolver(buscar("felix", CLIENTES))
    assert r.estado == "revisar" and r.elegido is None
    assert {c.codigo for c in r.candidatos} == {"C1", "C2"}


def test_resolver_sin_resultados():
    assert resolver(buscar("inexistente", CLIENTES)).estado == "ninguno"
    assert resolver(buscar("", CLIENTES)).estado == "ninguno"


def test_las_palabras_pueden_ir_en_cualquier_orden():
    assert [c.codigo for c in buscar("gomez felix", CLIENTES)] == ["C1"]


# ------------------------------------------------------------------ carga


def test_cargar_clientes_incluye_razon_social_y_nombre_comercial():
    cursor = CursorFalso([("C1 ", "RAZON UNO", "Comercial Uno"), ("C2", "RAZON DOS", None), ("C3", "", "  ")])
    assert cargar_clientes(cursor) == [("C1", "RAZON UNO"), ("C1", "Comercial Uno"), ("C2", "RAZON DOS")]


def test_cargar_articulos_omite_los_sin_descripcion():
    cursor = CursorFalso([("A1", "CUBIERTA DE EJEMPLO"), ("A2", None), ("A3 ", "  ")])
    assert cargar_articulos(cursor) == [("A1", "CUBIERTA DE EJEMPLO")]


def test_serie_del_anio():
    assert serie_del_anio(2026) == "A6"
    assert serie_del_anio(2027) == "A7"
