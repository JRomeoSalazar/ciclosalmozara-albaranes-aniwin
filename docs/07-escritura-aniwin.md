# Escritura en la base de datos de Aniwin

**Estado (04/12/2026):** implementada en `src/albaranes/escritura_aniwin.py` y `main.py --escribir-aniwin`, limitada a añadir líneas de texto. Probada con tests sobre una base de datos simulada; **falta probarla sobre una copia del `.MDB`** y que B la abra en Aniwin. Regla 1 del proyecto actualizada con el usuario.

## Por qué hay que ir con cuidado

- Aniwin calcula totales, IVA y stock y reparte un albarán en varias tablas (`caalcl` cabecera, `lialcl` líneas y quizá otras). Si el programa escribe algo que Aniwin no espera, el albarán o la facturación pueden quedar descuadrados sin que nadie lo note.
- Access no tiene transacciones fiables con otro programa abriendo el archivo a la vez.
- No tenemos documentación de Aniwin sobre su base de datos.

## Alcance propuesto para empezar

Escribir **solo líneas de texto** (sin artículo, cantidad 0 y precio 0), que son las que B escribe hoy a mano debajo de la línea `MO`. En principio no afectan a totales ni a stock. Los artículos y la mano de obra con precio los sigue poniendo B.

## Pasos antes de escribir una sola línea

1. **Copias de seguridad automáticas funcionando** y una prueba de restauración hecha ([04-copias-seguridad](04-copias-seguridad.md)).
2. **Ver qué toca Aniwin** con `python -m albaranes.comparar_mdb antes.mdb despues.mdb`:
   - Caso A: añadir una línea de texto a un albarán pendiente.
   - Caso B: añadir varias líneas de texto seguidas.
   - Caso C: añadir una línea de texto entre dos existentes (para saber cómo numera `lal_linea`).
   Con esto sabremos qué tablas y campos cambian, qué valores pone Aniwin en los campos que no se ven en pantalla y si cambia algo en la cabecera (`caalcl`) o en otras tablas.
3. **Preguntar al proveedor de Aniwin** si admite que otro programa añada líneas o si tiene alguna importación.
4. **Decidir** con los resultados si se puede escribir solo en `lialcl` sin tocar nada más. Si Aniwin cambia también otras tablas al añadir una línea de texto, se replantea.

## Resultados de las comparaciones

### Prueba 1 (04/12/2026): añadir una línea de ARTÍCULO (con código, cantidad 1 y precio)

Aniwin cambió **5 tablas** al guardar una sola línea:

| Tabla | Qué cambia |
| --- | --- |
| `lialcl` | Fila nueva: serie, nº, `lal_linea` (1, era la primera línea), código, almacén (`lal_alm`), cantidad, precio, IVA, precio de compra (`lal_precom`), margen (`lal_imargen`), representante (`lal_repre`) y descripción. |
| `caalcl` | Totales del albarán: `cal_impbru`, `cal_total` y `cal_totalfac` (con IVA). |
| `articu` | Stock y salidas del artículo: `art_stock`, `art_stockdi`, `art_salper`, `art_saleje` y fecha de última salida `art_fechauls`. |
| `almace` | Stock del artículo en el almacén: `alm_stock`. |
| `cliente` | Riesgo del cliente `cli_riesgo` (suma el importe) y fecha del último movimiento `cli_ulfecha`. |

Conclusión: **escribir líneas de artículo desde el programa queda descartado**. Habría que reproducir a mano los cálculos de Aniwin en 4 tablas más, y un error descuadraría stock, totales o el riesgo del cliente.

### Prueba 3 (04/12/2026): B pone el código de artículo en dos líneas de texto ya existentes

Aniwin cambió las mismas 5 tablas que en la prueba 1: rellena código, almacén, cantidad, precio, IVA, precio de compra y margen de la línea, **sustituye la descripción por la del artículo**, recalcula los totales del albarán, el stock del artículo y del almacén (creando la fila de almacén si no existía) y el riesgo del cliente. Conclusión: el programa puede escribir **todo** como texto, también "Trabajos y recambios", y B convierte en artículo las líneas que lo sean.

### Prueba 2 (04/12/2026): añadir dos líneas de TEXTO (sin código, cantidad 0, precio 0) a un albarán pendiente vacío

Aniwin cambió **solo 2 tablas**:

| Tabla | Qué cambia |
| --- | --- |
| `lialcl` | Una fila por línea, con `lal_linea` correlativo desde 1 y la descripción en `lal_des`. Todos los demás campos quedan vacíos (`''`), a 0 o a NULL (`lal_marca`, `lal_serieh`, `lal_nroh`): no se calcula IVA, margen, almacén ni representante. |
| `caalcl` | Solo `cal_usuario`, que pasó de `'a'` a `'A'`: es el usuario con el que se entra en Aniwin, que admite mayúsculas y minúsculas (confirmado por el usuario). No es un efecto de añadir la línea. Totales sin cambios. |

No cambian stock, artículos, almacenes ni clientes: **añadir una línea de texto solo cambia `lialcl`**.

Conclusión: **escribir líneas de texto es viable** añadiendo filas a `lialcl` con esos mismos valores. Lo que no sabemos:
- Si Aniwin muestra bien unas líneas que no ha escrito él (hay que probarlo abriendo en Aniwin una copia escrita por el programa).
- Si, sobre una línea de texto ya escrita, B puede poner después el código de artículo y Aniwin recalcula precio, totales y stock como en la prueba 1.

## Cómo funciona

1. `python -m albaranes.main --escribir-aniwin` (con `--dry-run` no escribe nada).
2. Comprueba `permitir_escritura = si` y que Aniwin está cerrado (no existe el `.ldb`); si no, no hace nada.
3. Hace una copia de seguridad del `.MDB` en `carpeta_copias`.
4. Para cada nota nueva: comprueba que el albarán está pendiente, añade sus líneas detrás de la última (`MAX(lal_linea) + 1`) con los valores que pone Aniwin en una línea de texto, y confirma. Si algo falla, se deshace ese albarán entero y la nota se reintenta en la siguiente ejecución.
5. No escribe dos veces en el mismo albarán: si el registro ya tiene una escritura suya en ese albarán (por ejemplo, por una nota repetida), la nota va a errores y hay que usar antes `--deshacer`.
6. Apunta cada escritura en `salida\escrituras_aniwin.jsonl`. `--deshacer SERIE NUMERO` quita la última escritura de ese albarán, salvo las líneas que B ya haya convertido en artículo o cambiado.
7. B abre el albarán, pone el código en las líneas de artículo y el precio en la de mano de obra; Aniwin recalcula.

Supuesto sin confirmar: `lal_repre` se copia de `cal_repre` de la cabecera (coincide en las pruebas). `cal_usuario` no se toca: es el usuario de inicio de sesión de Aniwin, no un dato de la línea.

## Primera escritura real (04/12/2026)

Sobre la base de datos de pruebas del usuario: albarán pendiente con 12 líneas escritas, con copia de seguridad previa. En Access, las filas tienen los mismos valores que pone Aniwin en una línea de texto y ninguna descripción pasa de 90 caracteres. Falta que B abra el albarán en Aniwin, convierta las líneas de artículo y lo imprima.

## Cómo probarlo por primera vez (sobre una COPIA)

1. Copia el `.MDB` real a otra carpeta y pon esa ruta en `ruta_mdb`; `permitir_escritura = si`.
2. Ejecuta `python -m albaranes.main --escribir-aniwin`.
3. Que B abra **la copia** con Aniwin (o con Access, si Aniwin no puede abrir otra ruta) y revise el albarán: que las líneas aparecen en orden, que se pueden editar y convertir en artículo, y que el albarán se imprime bien.
4. Solo entonces, apuntar `ruta_mdb` al archivo real.

## Condiciones de la escritura

- Solo con Aniwin **cerrado** en todos los equipos (sin `.ldb`).
- **Copia de seguridad justo antes**, verificada.
- Solo en albaranes **pendientes** (`cal_marca = 'P'`, sin nº de factura).
- Las líneas se **añaden** detrás de las existentes; nunca se modifican ni se borran.
- Primero se prueba siempre sobre una **copia**, y B revisa el albarán en Aniwin abriendo esa copia.
- Modo simulación que muestre lo que se escribiría, y registro de cada línea escrita para poder deshacerlo.
