# Hechos confirmados

Procede de las capturas y respuestas del usuario B. Los datos personales de las capturas **no se reproducen** aquí.

## Flujo actual

1. El usuario A dicta una nota de voz a Google Gemini con el nº de albarán y los trabajos realizados.
2. Gemini crea una nota en Google Keep.
3. El usuario B lee la nota y actualiza el albarán en Aniwin.

## Sistemas y equipo

| Elemento | Dato |
| --- | --- |
| Programa de gestión | Aniwin 4.3 |
| Base de datos | Archivo Access `C:\AniwinNET\FERNANDO .MDB` |
| Access | 64 bits |
| Python | No instalado en el equipo |
| Equipo | Se enciende y apaga a diario; se puede dejar encendido por la noche |
| Importación en Aniwin | Existe la posibilidad; formato sin confirmar |
| Cuenta de Google | Google Workspace Business Starter (cuenta de empresa) |
| Administración | El usuario tiene acceso a la consola de administración (admin.google.com) |
| Gemini y Keep con la cuenta Starter | Probado: Gemini crea la nota y aparece en Keep con esa cuenta |
| API de Keep con la cuenta Starter | **Probado y funciona**: cuenta de servicio con delegación en todo el dominio, ámbito `keep.readonly` (ver [`05-guia-api-keep.md`](05-guia-api-keep.md)). El inicio de sesión OAuth de usuario no funcionó (`invalid_scope`). |

## Nota de Keep creada por Gemini (lo visto en captura)

```
Albarán XXXX - Nombre cliente
Fecha: DD/MM/AAAA | Hora: HH:MM | Albarán Nº: XXXX
Cliente: Nombre cliente
Vehículo: <descripción breve>
```

El usuario B afirma que los trabajos se ordenan en secciones de **repuestos, trabajos realizados y recomendaciones**, en líneas de **90 caracteres** (lo que admite cada línea de Aniwin). **No hemos visto aún una nota completa.**

## Formato real de una nota de Keep (medido con `keep_formato`, contenido oculto)

- Título: `Albarán NNNN - <texto> <medida>"` (el título acaba en comilla de pulgadas).
- Cuerpo en **texto libre**, no en lista. Primera línea, todo seguido y sin `|`: `Fecha: ... Hora: ... Albarán: NNNN Cliente: [<marcador entre corchetes>] Vehículo: <descripción> / <color> / <medida>"` (unos 126 caracteres).
- Después, **tres secciones** con título sin dos puntos, y cada elemento en una línea que empieza por `• `, con una línea en blanco entre elementos.
- Un elemento largo puede continuar en la línea siguiente **sin viñeta** (corte automático de Keep, hacia los 60 caracteres).
- Las tres secciones son, por este orden: **trabajos y recambios juntos**, **informe técnico** y **recomendaciones**. Gemini no usa siempre el mismo título (confirmado por el usuario B): `DETALLE DE TRABAJOS Y RECAMBIOS`, `Detalles de trabajos y recambios`, `Trabajos y repuestos`, `Trabajos y recambios`, `Informe técnico`, `Recomendaciones`. El parser clasifica por palabras clave, no por el texto exacto.
- Repuestos y trabajos **no vienen separados** en la nota: están en la misma lista. Para distinguirlos habrá que buscar cada elemento en `articu` (los que coincidan con un artículo son repuestos).
- El cliente llega solo con el **nombre de pila** (el prompt de Gemini excluye los apellidos por la LPD). No sirve para identificar al cliente: el nº de albarán identifica el albarán y el cliente ya está en Aniwin.
- Los prompts de Gemini dicen líneas de 118 caracteres en uno y 100 en otro; la nota real sale hacia los 60. El parser no debe depender de la longitud de línea.

### Qué devuelve la API de Keep (medido el 04/12/2026)

- Campos de cada nota: `body`, `createTime`, `name`, `permissions`, `title`, `updateTime`. No hay etiquetas ni indicador de archivada.
- La cuenta devolvió solo 2 notas, una de albarán, aunque hay muchas archivadas con la etiqueta `Trabajo´26`. Hipótesis (sin confirmar): la API solo devuelve las notas no archivadas.
- La nota vista tiene 3 secciones, con 5 elementos de trabajos y recambios, 4 de informe técnico y 3 de recomendaciones, sin palabras en mayúsculas ni elementos de más de 90 caracteres. Una sola nota no basta para generalizar.

### Habilidad `crear-albaran` de Gemini (04/12/2026)

- El protocolo de Gemini pasa a ser una habilidad llamada `crear-albaran`, con títulos de sección fijos (`Trabajos y recambios`, `Informe técnico`, `Recomendaciones`), viñetas `• `, códigos de artículo entre corchetes, solo el nombre de pila y como máximo 100 caracteres por línea (un concepto largo sigue en la línea siguiente sin viñeta).
- Primera prueba: la API devolvió 3 notas de albarán. Los títulos `Informe técnico` y `Recomendaciones` aparecen en 2 notas; una nota tiene solo 2 secciones y otra no tiene campo Cliente. Hay 4 elementos de más de 90 caracteres, que el programa partirá en varias líneas de Aniwin.
- Detalle (04/12/2026): la nota de prueba de la habilidad cumple el formato al completo (3 títulos exactos y los 5 campos de cabecera). Otra nota del 03/12 usa un título antiguo para trabajos, pero se interpreta bien. Una tercera nota no tiene cabecera: irá a la carpeta de errores.
- Primera ejecución completa en simulación (04/12/2026): 2 notas correctas y 1 a errores (la que no tiene cabecera). En la nota antigua, Gemini partía una frase en dos viñetas; el parser ahora las une si la primera no acaba en signo de cierre y la segunda empieza en minúscula.

### Fallos de Gemini vistos en notas reales (04/12/2026)

- **Título de sección en la misma línea que la primera viñeta** ("Trabajos y recambios • Cambio de cadena"). El parser lo separa.
- **Número distinto en el título y en la cabecera** (título "Albarán 1015", cabecera "Albarán: 1542"). El parser lo rechaza: va a errores para que se corrija en Keep. Al guardar la nota corregida cambia su fecha de modificación y el programa la vuelve a leer.
- Notas antiguas sin cabecera ("Trabajos a realizar", "Materiales instalados"): van a errores.

## Albarán en Aniwin

- Pantalla "Albarán Cliente": serie y nº, cliente (por código), fecha, hora y estado (`Pendiente`, `Facturado`).
- Cuadrícula de líneas con: código, descripción, cantidad, precio, % descuento, % IVA, total, observaciones.
- Cliente y artículo se eligen desde una tabla de selección del programa.
- Ejemplo de líneas reales: artículos con código, y una línea de mano de obra `MOTUB` ("tubelizar rueda").
- Albarán impreso: concepto `MO`, descripción multilínea ("TRABAJOS REALIZADOS. MANO DE OBRA", informe técnico, recomendaciones), cantidad 1,00, IVA 21 %.

## Cómo rellena B las líneas del albarán (captura del 04/12/2026)

- **Todas las secciones de la nota** pasan a Aniwin: trabajos y recambios, informe técnico y recomendaciones.
- **Artículos:** una línea por artículo con su código, cantidad y precio. B copia la descripción dictada y busca a mano la referencia; el programa **no busca artículos**.
- **Mano de obra:** una línea con código `MO`, cantidad 1 y precio, cuya descripción es el primer trabajo. Debajo, líneas **solo de texto** (sin código, cantidad 0 y precio 0) con el detalle, empezando por `• `.
- Las líneas de texto pueden ser títulos numerados ("1. …:", "2. …:") con viñetas debajo. El informe y las recomendaciones también van como líneas de texto, a veces con prefijo ("• Recomendación: …").
- **Aniwin corta lo que pasa de 90 caracteres**: en la captura, una línea acaba con una palabra cortada. Por eso el programa parte cada concepto en líneas de 90 como máximo.

## Base de datos (capturas de Access)

- Tabla `caalcl`: cabecera de albaranes. Campos vistos: `cal_serie`, `cal_nro`, `cal_fecha`, `cal_cliente`, `cal_rsocial`, `cal_direc`, `cal_pobla`, `cal_provin`, `cal_cif`, `cal_ctacli`, `cal_tipo`, `cal_cpos`, `cal_fpago`, `cal_impbru`, `cal_dtogen`, `cal_dtopp`, `cal_tdtospp`, `cal_tdtosgen`, `cal_tdtos`, `cal_total`, `cal_repre`, `cal_bultos`, `cal_kilos`, `cal_portes`, `cal_marca`, `cal_acuenta`, `cal_tipocomi`, `cal_ref`, `cal_coment1`.
- Tablas que aparecen en el panel de Access: `caalcl`, `caalpr`, `caarpr`, `cabamo`, `bajasbo`, `BANCOS`, `CABASI`, entre otras.
- **Corrección:** `caalpr` NO son las líneas de albarán de cliente. Está vacía (0 filas) y corresponde a albaranes de proveedor. Las líneas están en `lialcl`.

## Mapa de tablas (exportado de la estructura real, 209 tablas)

Fuente: `esquema_aniwin.txt` (solo estructura; el archivo no se sube al repositorio).

| Qué | Tabla | Filas | Campos relevantes |
| --- | --- | --- | --- |
| Cabecera de albarán de cliente | `caalcl` | 5.640 | `cal_serie` y `cal_nro` (clave), `cal_fecha`, `cal_cliente` (código), `cal_rsocial`, `cal_total`, `cal_serief` y `cal_nrof` (probable factura asociada), `cal_observa` (texto largo) |
| Líneas de albarán de cliente | `lialcl` | 32.079 | `lal_serie`, `lal_nro` y `lal_linea` (clave), `lal_cod` (artículo), `lal_des` (descripción, 100 caracteres), `lal_cant`, `lal_precio`, `lal_dto`, `lal_iva`, `lal_alm` |
| Clientes | `cliente` | 2.268 | `cli_cod`, `cli_rsocial`, `cli_nomcom`, `cli_cif`, `cli_tfno1`, `cli_email` |
| Artículos | `articu` | 10.004 | `art_cod`, `art_des`, `art_preven1` a `art_preven4`, `art_tipoiva`, `art_unimed` |
| Contadores | `contad` | 31 | `ctd_serie`, `ctd_nroalb` (número de albarán por serie) |
| Facturas emitidas y sus líneas | `facemi` y `lifacl` | 5.460 y 36.402 | Por analizar |
| Albarán de proveedor | `caalpr` y `lialpr` | 0 | Sin uso |

## Estado de los albaranes (confirmado con la base de datos real)

Analizados los 5.640 albaranes de `caalcl` con `diagnostico_estado.py` (solo marcas, sin datos personales):

| `cal_marca` | Significado | Albaranes | Nº de factura (`cal_nrof`) |
| --- | --- | --- | --- |
| `F` | Facturado | 5.460 | 5.459 con número y 1 sin número (caso a revisar) |
| `P` | Pendiente | 180 | Ninguno |

- Que el albarán esté impreso (`cal_impreso`) **no** cambia el estado: 166 de los 180 pendientes ya están impresos.
- `cal_tipo` vale `S` en todos; `cal_actua`, `cal_expor` y `cal_finobra` no distinguen nada.
- **Regla adoptada:** un albarán es editable solo si `cal_marca = 'P'` y no tiene nº de factura. Cualquier otra combinación (incluida `F` sin número de factura) va a revisión manual.

## Cómo se obtiene el albarán al dictar (confirmado por el usuario B)

- El usuario A saca el nº de albarán de Aniwin y lo dicta.
- El albarán **ya existe** en Aniwin cuando A dicta. Por tanto, si la consulta de solo lectura no lo encuentra, la nota va a revisión (no se asume que sea nuevo).
- Los repuestos se dictan por **nombre**; si hay nombres parecidos, A añade el **código** del artículo para que B los distinga. El parser debe reconocer también códigos exactos de `articu.art_cod`.
- La serie es siempre "A" + (año − 2020): 2026 = A6, 2027 = A7. En diciembre se cierra todo, por lo que no se mezclan años.

## Pendientes y numeración (medido el 03/12/2026 en la base real)

- 180 albaranes pendientes: todos tienen cliente; 25 sin líneas y 155 con líneas.
- Los albaranes recientes (A6 1469 a 1489) ya existen con cliente, y varios con 0 líneas: son los que A dicta.
- En `contad`, el contador de A6 (1489) coincide con el mayor nº guardado, así que guarda el **último nº usado**, no el siguiente (coincide también en D0, D6, I3, I4).
- Algunos pendientes llevan fecha 31/12/2026 aunque sean de números antiguos: la fecha de un pendiente no sirve para saber cuándo se creó.

## Decisiones tomadas

- No escribir directamente en las tablas de Aniwin: calcula totales, IVA y stock, y guarda datos repartidos en varias tablas.
- Python de 64 bits (coincide con Access de 64 bits).
- Copias de seguridad periódicas del `.MDB` (ver [`04-copias-seguridad.md`](04-copias-seguridad.md)).
- Fase 1 sin tocar Aniwin; Fase 2 solo con lectura.
