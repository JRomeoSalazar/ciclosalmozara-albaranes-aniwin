# Fase 2: lectura de la base de datos de Aniwin (solo lectura)

**Estado:** estructura de tablas conocida y regla de estado confirmada. Implementado en `src/albaranes/aniwin_lectura.py` (estado del albarán, carga de clientes y artículos, emparejamiento de nombres), con tests sobre datos inventados. Falta probarlo contra la base de datos real y conectarlo con el flujo de Keep.

## Qué debe resolver

| ID | Necesidad | Tablas implicadas |
| --- | --- | --- |
| RF-11 | Buscar el código de cliente a partir del nombre de la nota. | Clientes (por identificar) |
| RF-12 | Buscar el código de los artículos citados en la sección de repuestos. | Artículos (por identificar) |
| RF-13 | Comprobar que el albarán existe y que no está `Facturado`. | `caalcl` (cabecera, con serie y nº) |
| RF-14 | Dejar para revisión del usuario B los casos ambiguos o no encontrados. | Ninguna |

## Decisiones de diseño

- **El emparejamiento se hace en Python, no con `LIKE`**: se cargan clientes (2.268) y artículos (10.004) en memoria y se comparan sin tildes ni mayúsculas, así que "Félix" y "FELIX" coinciden.
- **Nunca se adivina:** si hay un único mejor candidato, se propone; si hay varios con la misma puntuación o ninguno, el caso va a revisión del usuario B.
- **Estado:** solo es editable un albarán con `cal_marca = 'P'` y sin nº de factura.

## Reglas de seguridad

1. **Solo lectura.** Nada de `INSERT`, `UPDATE` ni `DELETE`. Conexión con `ReadOnly=1`.
2. Para explorar, trabajar sobre una **copia** del `.MDB`. Antes de producción, valorar si la lectura directa del archivo abierto por Aniwin es segura o si es mejor copiarlo antes de leer.
3. **Datos reales fuera del repositorio, de los tests y de los chats.** Los tests usan una base de datos de prueba ficticia o datos simulados.
4. Las copias de seguridad del [documento 04](04-copias-seguridad.md) se hacen **antes** de cualquier prueba nueva.

## Requisitos en el equipo de Aniwin

- Windows y Python de **64 bits** (coincide con Access de 64 bits).
- Controlador *Microsoft Access Driver (\*.mdb, \*.accdb)* de 64 bits. Si Office de 64 bits está instalado, ya debería estar.
- `pyodbc` (se instala con `pip install -r requirements.txt` en Windows).

## Pasos

1. **Exportar la estructura** (sin datos): `python -m albaranes.esquema_access --contar`. Genera `esquema_aniwin.txt`. Trabaja sobre una copia temporal y no lee filas.
2. **Identificar tablas**: clientes, artículos, líneas de albarán, estados. Se contrasta con la pantalla de Aniwin.
3. **Consultas de solo lectura** con ejemplos ficticios o anonimizados: cliente por nombre, artículo por descripción, estado de un albarán.
4. **Reglas de emparejamiento**: qué hacer con nombres repetidos, coincidencias parciales y artículos no encontrados (siempre a revisión, nunca adivinar).
5. **Integrar** en el flujo: Keep, parser, búsquedas y texto final para Aniwin.

## Qué no se resuelve aquí

- **Escribir** el albarán en Aniwin. Sigue pendiente de la duda 4 (formato de importación) y de la regla de no escribir en el `.MDB`.
- El formato real de la nota completa de Keep (duda 3), necesario para el parser.
