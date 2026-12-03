from albaranes.keep_formato import (
    ETIQUETAS_CONOCIDAS,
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
