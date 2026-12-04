# Aspectos abiertos

## A. Dudas que bloquean el diseño

| # | Duda | Por qué importa | Responde |
| --- | --- | --- | --- |
| 1 | ~~¿La cuenta de Google es personal o Workspace?~~ **Resuelta:** Workspace Business Starter con acceso de administrador, y la API de Keep **funciona** con cuenta de servicio y delegación (ver [`05-guia-api-keep.md`](05-guia-api-keep.md)). | Keep solo tiene API oficial con Workspace. | Resuelta |
| 1b | ~~¿Con qué cuenta dicta el usuario A a Gemini?~~ **Decidido:** el usuario A dictará con la misma cuenta Starter con la que se accede a la API. **Falta comprobar** que Gemini, con esa cuenta, crea las notas en su Keep (ver 1c). | La delegación se hace sobre la cuenta donde se guardan las notas. | Resuelta |
| 1c | ~~Con la cuenta Starter, ¿Gemini crea la nota en Keep?~~ **Resuelta:** probado, la nota aparece en Keep con la cuenta Starter. | Confirmado que la integración Gemini y Keep funciona en esa edición. | Resuelta |
| 2 | ~~¿Gemini puede enviar la nota a Google Tasks u otro destino?~~ **Ya no hace falta:** la API de Keep funciona. | Era el plan B. | Descartada |
| 3 | ~~¿Cómo es una nota de Keep completa?~~ | **Resuelta:** formato definido por la habilidad `crear-albaran` y comprobado con una nota de prueba (todos los títulos y campos exactos). Ver doc 01. | Resuelta |
| 4 | ¿Qué formato de importación admite Aniwin 4.3? | **Aplazada (04/12/2026):** de momento la salida es un archivo de texto por albarán y B lo pasa a mano línea a línea, para validar el proceso. El objetivo final es escribir en la base de datos (ver duda 17). | Aplazada |

## B. Otras dudas

5. ¿La importación crea albaranes nuevos o actualiza uno existente? **Resuelta en lo esencial:** el albarán ya existe cuando A dicta (confirmado por B y por la base de datos: los pendientes recientes ya tienen cliente y a veces 0 líneas). Pendiente solo: si la importación (duda 4) añade líneas a uno que ya las tiene; 155 de 180 pendientes ya tienen líneas, así que el programa debe AÑADIR, nunca sustituir.
6. ~~¿Cómo se relaciona el nº dictado con la serie y el nº de Aniwin?~~ **Resuelta:** la serie empieza siempre por A y cambia cada año (2026 = A6, 2027 = A7), es decir, "A" + (año − 2020). En diciembre se cierra todo, así que nunca habrá notas de un año procesadas en el siguiente. A dicta solo el nº, que saca de Aniwin. Queda un detalle menor: qué serie viene en 2030 (¿A10?).
7. ~~¿El cliente se identifica solo por nombre?~~ **Ya no aplica:** el albarán ya existe en Aniwin con su cliente (180 de 180 pendientes tienen cliente), así que el programa no busca clientes.
8. ¿Los repuestos se dictan por nombre? ¿Quién fija códigos y precios (`MO`, `MOTUB`)?
9. ~~¿Las líneas están en `caalpr`?~~ **Resuelta:** no; están en `lialcl` (`caalpr` está vacía y es de proveedor).
9b. ~~¿Dónde guarda Aniwin el estado Pendiente/Facturado?~~ **Resuelta:** en `caalcl.cal_marca` (`P` pendiente, `F` facturado). Ver `docs/01`.
9c. Un albarán facturado con marca `F` pero sin nº de factura (1 de 5.640): ¿error de datos o un caso real? Por ahora va a revisión.
10. ¿Nombre exacto del archivo (¿espacio antes de `.MDB`?) y cuántos usuarios lo usan a la vez?
11. ¿Existen copias de seguridad hoy? ¿Dónde se guardarán las nuevas?
12. ¿En qué equipo se instala Python, con qué permisos?
13. ¿Existe una empresa o copia de pruebas en Aniwin?
14. ¿Qué se hace con las notas procesadas y con las que dan error?

## C. Ideas con base parcial (no cerradas)

| Aspecto | Idea actual | Qué falta para cerrarla |
| --- | --- | --- |
| Origen de datos | Abstraer el origen (`carpeta`, `tasks`, `gmail`, `sheets`) para cambiarlo sin tocar el resto. Desarrollo con carpeta de `.txt`. | Respuestas 1 y 2. |
| Formato de nota | El parser busca etiquetas `Repuestos:`, `Trabajos realizados:`, `Recomendaciones:` y la línea `Fecha: ... \| Hora: ... \| Albarán Nº: ...`. | Una nota completa real. |
| Si el origen es Tasks/Gmail | Instrucción fija en Gemini para forzar el formato de etiquetas. | Respuesta 2. |
| Salida | Texto listo para pegar en la descripción de Aniwin, líneas de 90 caracteres. Después, archivo de importación. | Respuesta 4. |
| Fase 2 | Con `pyodbc`, solo lectura, buscar código de cliente y artículos, y comprobar que el albarán no está `Facturado`. | Respuestas 7, 8 y 9. |
| Copias | Diaria + una antes de cada importación; 30 diarias y 12 mensuales; segunda ubicación fuera del equipo. | Respuesta 11. |
| Notas con error | Mover a carpeta de errores y avisar; nunca descartar. | Respuesta 14. |
| Programación | Programador de tareas de Windows, al iniciar sesión y cada pocos minutos. | Respuesta 12. |

15. ~~¿Qué secciones se pasan a Aniwin?~~ **Resuelta:** todas. Los artículos se copian tal como se dictaron; el usuario B pone la referencia a mano, así que el programa no busca artículos.
16. ~~¿Títulos de sección como líneas o como prefijo?~~ **Resuelta:** como prefijo, igual que en los albaranes de B, con los títulos de la habilidad: "• Informe técnico: …", "• Recomendaciones: …". Los trabajos y recambios van sin prefijo.
17. **Escribir directamente en la base de datos de Aniwin** — **Decidido e implementado (04/12/2026):** solo líneas de texto al final de albaranes pendientes; B convierte en artículo las que lo sean. Falta la prueba sobre una copia abierta en Aniwin. Texto original de la duda: es el objetivo final que plantea el usuario. Hoy lo prohíbe la regla 1 del proyecto porque Aniwin calcula totales, IVA y stock y reparte datos en varias tablas (`caalcl`, `lialcl`, `contad`…). Antes de cambiar la regla hay que: (a) saber qué tablas y campos toca Aniwin al añadir una línea de texto (cantidad 0, sin artículo), comparando una copia antes y después; (b) decidir si basta con añadir líneas de texto, que no afectan a totales ni stock, dejando los artículos a B; (c) hacerlo solo con Aniwin cerrado y copia de seguridad previa; (d) preguntar al proveedor de Aniwin si lo admite. Mientras tanto, la salida es un archivo. **Formato validado por B (04/12/2026).** **Comprobado (04/12/2026):** una línea de artículo cambia 5 tablas (descartado escribirlas); una línea de texto solo añade una fila en `lialcl` (viable). Plan detallado en [07-escritura-aniwin](07-escritura-aniwin.md).
