from albaranes.diagnostico_estado import MARCAS, agrupar_estados, formatear_resumen


def _fila(nro_factura, **marcas):
    base = {m: "" for m in MARCAS}
    base.update(marcas)
    return (*[base[m] for m in MARCAS], nro_factura)


def test_agrupa_por_combinacion_de_marcas_y_factura():
    filas = [_fila(0), _fila(0), _fila(77, cal_marca="F"), _fila(None)]
    cuenta = agrupar_estados(filas)
    assert sum(cuenta.values()) == 4
    assert max(cuenta.values()) == 3  # tres sin factura y con las mismas marcas (None cuenta como sin factura)
    claves_con_factura = [k for k in cuenta if k[-1] is True]
    assert len(claves_con_factura) == 1


def test_none_se_trata_como_vacio():
    cuenta = agrupar_estados([_fila(0, cal_marca=None), _fila(0, cal_marca="")])
    assert len(cuenta) == 1


def test_formato_ordena_de_mas_a_menos_frecuente():
    cuenta = agrupar_estados([_fila(0)] * 3 + [_fila(5, cal_marca="F")])
    texto = formatear_resumen(cuenta)
    assert texto.splitlines()[0] == "Albaranes analizados: 4"
    primera = texto.splitlines()[2]
    assert primera.strip().startswith("3")
    assert "con_nº_de_factura=no" in primera
    assert "con_nº_de_factura=sí" in texto
