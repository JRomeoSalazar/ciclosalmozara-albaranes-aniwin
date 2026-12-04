from pathlib import Path

import pytest

from albaranes.main import formatear_salida, lineas_de_elemento
from albaranes.parser import Elemento, NotaInvalida, es_continuacion, interpretar, leer_cabecera

EJEMPLO = Path(__file__).parent.parent / "examples" / "nota_ejemplo.txt"


def test_nota_de_ejemplo():
    n = interpretar(EJEMPLO.read_text(encoding="utf-8"))
    assert n.numero == 1
    assert n.cliente == "Nombre"
    assert (n.fecha, n.hora) == ("29/09/2026", "09:30")
    assert n.vehiculo.startswith("Bicicleta eléctrica de ejemplo")
    assert len(n.trabajos) == 3 and len(n.informe) == 2 and len(n.recomendaciones) == 2
    assert n.trabajos[1] == Elemento("1 dosis de líquido tubeless de ejemplo", "CODIGO01")
    assert n.trabajos[2].texto.endswith("comprobación de estanqueidad")  # línea partida unida
    assert n.avisos == []


def test_cabecera_antigua_con_barras_y_albaran_n():
    campos = leer_cabecera("Fecha: 01/01/2026 | Hora: 10:00 | Albarán Nº: 7 | Cliente: [Ana]")
    assert campos == {"fecha": "01/01/2026", "hora": "10:00", "albaran": "7", "cliente": "[Ana]"}


def test_titulos_antiguos_y_cliente_entre_corchetes():
    texto = (
        "Fecha: 01/01/2026 Hora: 10:00 Albarán: 7 Cliente: [Ana] Vehículo: Bici\n\n"
        "DETALLE DE TRABAJOS Y RECAMBIOS\n• Ajuste de frenos\n\n"
        "INFORME TÉCNICO\n• Pastillas al 50 %.\n"
    )
    n = interpretar(texto)
    assert n.cliente == "Ana" and n.trabajos == [Elemento("Ajuste de frenos")]
    assert n.avisos == ["No hay sección de recomendaciones."]


def test_sin_cabecera_es_invalida():
    with pytest.raises(NotaInvalida, match="número de albarán"):
        interpretar("Trabajos y recambios\n• Algo\n\nRepuestos\n• Otra cosa")


def test_numero_no_numerico_es_invalido():
    with pytest.raises(NotaInvalida, match="no es un número"):
        interpretar("Fecha: 01/01/2026 Albarán: XXXX\n\nTrabajos y recambios\n• Algo")


def test_sin_trabajos_es_invalida():
    with pytest.raises(NotaInvalida, match="trabajos"):
        interpretar("Fecha: 01/01/2026 Albarán: 7\n\nRecomendaciones\n• Algo")


def test_seccion_desconocida_y_repetida_generan_avisos():
    texto = (
        "Albarán: 7\n\nTrabajos y recambios\n• Uno\n\nOtra cosa\n• Dos\n\nTrabajos y repuestos\n• Tres\n"
    )
    n = interpretar(texto)
    assert [e.texto for e in n.trabajos] == ["Uno", "Tres"]
    assert any("no reconocida" in a for a in n.avisos)
    assert any("repetida" in a for a in n.avisos)


def test_salida_ajusta_cada_concepto_a_90():
    n = interpretar(EJEMPLO.read_text(encoding="utf-8"))
    texto = formatear_salida(n, 90)
    assert texto.startswith("Albarán 1\n\n• Cubierta de ejemplo 700x35\n")
    assert "• 1 dosis de líquido tubeless de ejemplo [CODIGO01]" in texto
    assert "• Informe técnico: Se sustituye la cubierta trasera" in texto
    assert "• Recomendaciones: Revisar la presión cada dos semanas." in texto
    assert max(len(l) for l in texto.splitlines()) <= 90


def test_concepto_largo_sigue_sangrado_sin_pasar_de_90():
    lineas = lineas_de_elemento("palabra " * 30, 90)
    assert lineas[0].startswith("• ") and all(l.startswith("  ") for l in lineas[1:])
    assert len(lineas) > 1 and max(len(l) for l in lineas) <= 90


def test_une_frase_partida_en_dos_vinetas():
    texto = (
        "Albarán: 7\n\nTrabajos y recambios\n• Ajuste\n\nInforme técnico\n"
        "• Revisión de frenos.\n\n• Sustitución de sirga y colocación de\n\n• terminales. Montaje de cubierta.\n"
    )
    n = interpretar(texto)
    assert [e.texto for e in n.informe] == [
        "Revisión de frenos.",
        "Sustitución de sirga y colocación de terminales. Montaje de cubierta.",
    ]


def test_es_continuacion():
    assert es_continuacion("colocación de", "terminales")
    assert not es_continuacion("Fin de frase.", "terminales")
    assert not es_continuacion("Cable de cambio", "2 terminales")
    assert not es_continuacion("Cable de cambio", "Cubierta")


def test_titulo_de_seccion_en_la_misma_linea_que_la_vineta():
    texto = (
        "Fecha: 04/12/2026 Hora: 13:43 Albarán: 7 Cliente: Nombre Vehículo: Bici\n\n"
        "Trabajos y recambios • Cambio de cadena\n\n• Cámara trasera\n\n"
        "Informe técnico • Se cambia la cadena.\n\nRecomendaciones\n• Engrasar.\n"
    )
    n = interpretar(texto)
    assert [e.texto for e in n.trabajos] == ["Cambio de cadena", "Cámara trasera"]
    assert [e.texto for e in n.informe] == ["Se cambia la cadena."]
    assert n.avisos == []


def test_numero_distinto_en_titulo_y_cabecera_es_invalido():
    texto = "Albarán: 7\n\nTrabajos y recambios\n• Algo"
    assert interpretar(texto, "Albarán 7 - Nombre").numero == 7
    with pytest.raises(NotaInvalida, match="título .* dice albarán 8"):
        interpretar(texto, "Albarán 8 - Nombre")
