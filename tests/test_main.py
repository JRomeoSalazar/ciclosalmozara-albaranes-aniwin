from pathlib import Path

from albaranes.main import leer_registro, procesar_notas

EJEMPLO = (Path(__file__).parent.parent / "examples" / "nota_ejemplo.txt").read_text(encoding="utf-8")


def _nota(id_, titulo, texto, hora="10"):
    return {"name": id_, "title": titulo, "updateTime": f"2026-12-04T{hora}:00:00Z", "body": {"text": {"text": texto}}}


NOTAS = [
    _nota("notes/a", "Albarán 1 - Nombre", EJEMPLO, "10"),
    _nota("notes/b", "Albarán sin cabecera", "Trabajos y recambios\n• Algo", "11"),
    _nota("notes/c", "Lista de la compra", "pan", "12"),
]


def test_procesa_correctas_y_guarda_errores(tmp_path):
    salida, errores = tmp_path / "salida", tmp_path / "errores"
    salida.mkdir(), errores.mkdir()
    correctas, fallos, nuevos = procesar_notas(NOTAS, set(), 90, salida, errores, dry_run=False)
    assert (correctas, fallos) == (1, 1)
    # La lista de la compra no es un albarán. La nota con error se apunta con su fecha de modificación.
    assert nuevos == ["notes/a", "notes/b@2026-12-04T11:00:00Z"]
    assert (salida / "albaran_1.txt").read_text(encoding="utf-8").startswith("Albarán 1")
    error = (errores / "nota_notes_b.txt").read_text(encoding="utf-8")
    assert error.startswith("MOTIVO:") and "• Algo" in error


def test_no_repite_notas_del_registro(tmp_path):
    registro = {"notes/a", "notes/b@2026-12-04T11:00:00Z"}
    correctas, fallos, nuevos = procesar_notas(NOTAS, registro, 90, tmp_path, tmp_path, dry_run=False)
    assert (correctas, fallos, nuevos) == (0, 0, [])


def test_una_nota_con_error_corregida_en_keep_se_vuelve_a_procesar(tmp_path):
    corregida = dict(NOTAS[1], updateTime="2026-12-04T15:00:00Z")
    registro = {"notes/a", "notes/b@2026-12-04T11:00:00Z"}
    _c, fallos, nuevos = procesar_notas([NOTAS[0], corregida], registro, 90, tmp_path, tmp_path, dry_run=False)
    assert fallos == 1 and nuevos == ["notes/b@2026-12-04T15:00:00Z"]


def test_albaran_que_no_existe_va_a_errores_y_se_reintenta(tmp_path):
    def comprobar(numero):
        return "en Aniwin está 'no existe'" if numero == 1 else None

    correctas, fallos, nuevos = procesar_notas(NOTAS[:1], set(), 90, tmp_path, tmp_path, dry_run=False, comprobar=comprobar)
    assert (correctas, fallos, nuevos) == (0, 1, [])  # no se registra: se reintentará
    assert "no existe" in (tmp_path / "nota_notes_a.txt").read_text(encoding="utf-8")
    assert not (tmp_path / "albaran_1.txt").exists()


def test_dry_run_no_escribe(tmp_path, capsys):
    procesar_notas(NOTAS, set(), 90, tmp_path, tmp_path, dry_run=True)
    assert list(tmp_path.iterdir()) == []
    assert "--- albarán 1 ---" in capsys.readouterr().out


def test_leer_registro(tmp_path):
    ruta = tmp_path / "r.txt"
    assert leer_registro(ruta) == set()
    ruta.write_text("notes/a\n\nnotes/b\n", encoding="utf-8")
    assert leer_registro(ruta) == {"notes/a", "notes/b"}


def test_escribe_en_aniwin_las_mismas_lineas_del_archivo(tmp_path):
    escritas = []

    def escribir(nota, lineas, id_nota):
        escritas.append((nota.numero, lineas, id_nota))
        return "ok"

    correctas, fallos, nuevos = procesar_notas(NOTAS[:1], set(), 90, tmp_path, tmp_path, dry_run=False, escribir=escribir)
    assert (correctas, fallos, nuevos) == (1, 0, ["notes/a"])
    numero, lineas, id_nota = escritas[0]
    assert (numero, id_nota) == (1, "notes/a")
    archivo = (tmp_path / "albaran_1.txt").read_text(encoding="utf-8").splitlines()
    assert archivo[2:] == lineas  # el archivo es "Albarán N", línea en blanco y las mismas líneas


def test_si_falla_la_escritura_se_reintenta(tmp_path):
    def escribir(nota, lineas, id_nota):
        raise RuntimeError("base de datos bloqueada")

    correctas, fallos, nuevos = procesar_notas(NOTAS[:1], set(), 90, tmp_path, tmp_path, dry_run=False, escribir=escribir)
    assert (correctas, fallos, nuevos) == (0, 1, [])


def test_albaran_facturado_no_se_reintenta(tmp_path):
    def comprobar(numero):
        return "en Aniwin está 'facturado' (serie A6)"

    correctas, fallos, nuevos = procesar_notas(NOTAS[:1], set(), 90, tmp_path, tmp_path, dry_run=False, comprobar=comprobar)
    assert (correctas, fallos) == (0, 1)
    assert nuevos == ["notes/a@2026-12-04T10:00:00Z"]  # apuntada como error; vuelve si se edita la nota
