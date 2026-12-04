from albaranes.keep_formato import (
    ETIQUETAS_CONOCIDAS,
    clasificar_titulo,
    partir_secciones,
    resumen_formato,
    describir,
    elegir_notas,
    enmascarar,
    etiquetas_repetidas,
    texto_de_nota,
)


def test_enmascara_datos_y_conserva_etiquetas():
    texto = "Cliente: Félix López\nFecha: 29/09/2026 | Hora: 09:30 | Albarán Nº: 1226"
    assert enmascarar(texto) == (
        "Cliente: Xxxxx Xxxxx\nFecha: 99/99/9999 | Hora: 99:99 | Albarán Nº: 9999"
    )


def test_conserva_titulos_de_seccion_y_oculta_su_contenido():
    texto = "Repuestos:\nCubierta Ruban 700x35\n\nTrabajos realizados:\nCambio de cubierta"
    resultado = enmascarar(texto)
    lineas = resultado.splitlines()
    assert lineas[0] == "Repuestos:" and lineas[3] == "Trabajos realizados:"
    assert len(resultado) == len(texto)
    assert set(lineas[1]) <= set("Xx9 ") and set(lineas[4]) <= set("Xx9 ")
    assert "ubierta" not in resultado


def test_un_nombre_antes_de_dos_puntos_se_oculta():
    # No es una etiqueta conocida, aunque tenga forma de etiqueta.
    assert enmascarar("Pedro Gómez: urgente") == "Xxxxx Xxxxx: xxxxxxx"


def test_una_etiqueta_desconocida_se_conserva_si_se_repite_en_varias_notas():
    nota1 = "Garantía: sí\nCliente: Ana"
    nota2 = "Garantía: no\nCliente: Luis"
    nota3 = "Pedro Gómez: urgente"
    repetidas = etiquetas_repetidas([nota1, nota2, nota3])
    assert repetidas == {"garantia", "cliente"}
    assert enmascarar(nota1, ETIQUETAS_CONOCIDAS | repetidas) == "Garantía: xx\nCliente: Xxx"
    assert enmascarar(nota3, ETIQUETAS_CONOCIDAS | repetidas) == "Xxxxx Xxxxx: xxxxxxx"


def test_etiqueta_larga_se_oculta():
    texto = "uno dos tres cuatro: dato"
    assert enmascarar(texto) == "xxx xxx xxxx xxxxxx: xxxx"


def test_texto_de_nota_en_texto_libre_y_en_lista():
    assert texto_de_nota({"body": {"text": {"text": "hola\nmundo"}}}) == "hola\nmundo"
    lista = {"body": {"list": {"listItems": [
        {"text": {"text": "uno"}, "checked": True, "childListItems": [{"text": {"text": "sub"}}]},
        {"text": {"text": "dos"}},
    ]}}}
    assert texto_de_nota(lista) == "[x] uno\n    [ ] sub\n[ ] dos"


def test_elige_albaranes_recientes_y_activos():
    notas = [
        {"title": "Albarán 1", "updateTime": "2026-10-01T10:00:00Z"},
        {"title": "Compra", "updateTime": "2026-10-05T10:00:00Z"},
        {"title": "Albarán 3", "updateTime": "2026-10-03T10:00:00Z"},
        {"title": "Albarán 2", "updateTime": "2026-10-02T10:00:00Z", "trashed": True},
    ]
    assert [n["title"] for n in elegir_notas(notas, 5)] == ["Albarán 3", "Albarán 1"]
    assert [n["title"] for n in elegir_notas(notas, 1)] == ["Albarán 3"]


def test_describir_no_muestra_datos_reales():
    nota = {"title": "Albarán 1226 - Félix", "body": {"text": {"text": "Cliente: Félix\nTrabajos realizados:\nAjuste de rueda"}}}
    texto = describir(nota)
    assert "Félix" not in texto and "1226" not in texto and "Ajuste" not in texto
    assert "Trabajos realizados:" in texto
    assert "Longitud de cada línea: [14, 20, 15]" in texto


NOTA = (
    "Fecha: 01/01/2026 Hora: 10:00 Albarán: 1 Cliente: [Ana] Vehículo: Bici / Roja / 29\"\n\n"
    "Detalle de trabajos y recambios\n"
    "• Cambio de cubierta\n\n"
    "• Cámara de aire LIQUIDODOSISROAD y válvula larga\n"
    "para llanta ancha\n\n"
    "Informe técnico\n"
    "• Se revisa la rueda delantera.\n\n"
    "Recomendaciones\n"
    "• Revisar presión cada mes."
)


def test_clasifica_las_variantes_de_titulo():
    assert clasificar_titulo("DETALLE DE TRABAJOS Y RECAMBIOS") == "trabajos"
    assert clasificar_titulo("Trabajos y repuestos") == "trabajos"
    assert clasificar_titulo("Informe técnico") == "informe"
    assert clasificar_titulo("RECOMENDACIONES") == "recomendaciones"
    assert clasificar_titulo("Otra cosa") is None


def test_parte_secciones_y_une_lineas_continuadas():
    cabecera, secciones = partir_secciones(NOTA)
    assert cabecera.startswith("Fecha: 01/01/2026") and "Vehículo" in cabecera
    assert [t for t, _e in secciones] == ["Detalle de trabajos y recambios", "Informe técnico", "Recomendaciones"]
    assert secciones[0][1] == ["Cambio de cubierta", "Cámara de aire LIQUIDODOSISROAD y válvula larga para llanta ancha"]
    assert secciones[2][1] == ["Revisar presión cada mes."]


def test_resumen_no_muestra_contenido_y_cuenta_titulos_repetidos():
    notas = [{"title": "Albarán 1", "body": {"text": {"text": NOTA}}}] * 2
    resumen = resumen_formato(notas)
    assert "2 × Detalle de trabajos y recambios  [trabajos]" in resumen
    assert "posible código): 2 de 8" in resumen
    assert "Campo Cliente: entre corchetes: 2" in resumen
    assert "cubierta" not in resumen and "Ana" not in resumen and "presión" not in resumen


def test_resumen_detalla_cada_nota_sin_contenido():
    nota = {"title": "Albarán 1", "createTime": "2026-12-04T10:00:00Z", "body": {"text": {"text": NOTA}}}
    resumen = resumen_formato([nota])
    assert "Nota 1 (creada 2026-12-04): secciones ['trabajos', 'informe', 'recomendaciones']" in resumen
    assert "títulos exactos del protocolo [False, True, True]" in resumen
    assert "campos de cabecera ['Fecha', 'Hora', 'Albarán', 'Cliente', 'Vehículo']" in resumen
