# Escritura en la base de datos de Aniwin (planificación, sin implementar)

**Estado:** solo planificación. La regla 1 del proyecto (**nunca escribir en el `.MDB`**) sigue vigente hasta completar los pasos 1 a 4. Duda 17 en [02-aspectos-abiertos](02-aspectos-abiertos.md).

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

### Prueba 2 (pendiente): añadir una línea de TEXTO (sin código, cantidad 0, precio 0)

Es la que de verdad importa para el alcance propuesto. Si solo cambia `lialcl`, la escritura de líneas de texto es viable. Si cambia también `caalcl` u otras tablas, hay que saber qué y por qué.

## Condiciones de la escritura (cuando se implemente)

- Solo con Aniwin **cerrado** en todos los equipos (sin `.ldb`).
- **Copia de seguridad justo antes**, verificada.
- Solo en albaranes **pendientes** (`cal_marca = 'P'`, sin nº de factura).
- Las líneas se **añaden** detrás de las existentes; nunca se modifican ni se borran.
- Primero se prueba siempre sobre una **copia**, y B revisa el albarán en Aniwin abriendo esa copia.
- Modo simulación que muestre lo que se escribiría, y registro de cada línea escrita para poder deshacerlo.
