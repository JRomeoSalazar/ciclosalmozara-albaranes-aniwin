from albaranes.aniwin_lectura import EstadoAlbaran, estado_albaran, normalizar, serie_del_anio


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


def test_serie_del_anio():
    assert serie_del_anio(2026) == "A6"
    assert serie_del_anio(2027) == "A7"
