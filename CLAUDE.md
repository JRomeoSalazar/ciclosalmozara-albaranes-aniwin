# CLAUDE.md

Guía para trabajar en este repositorio. Idioma del proyecto: **español** (código, comentarios, documentación y commits).

## Qué es

Automatiza el paso final del flujo de albaranes de un taller: notas dictadas a Gemini (usuario A) → texto listo para **Aniwin 4.3** (usuario B). Fase 1: preparar el texto. Fase 2: comprobar el albarán en el `.MDB` (solo lectura) y añadir las líneas de texto (escritura limitada, ver regla 1).

Antes de cambiar nada, leer:

- `docs/01-hechos-confirmados.md`: lo que sabemos con certeza.
- `docs/02-aspectos-abiertos.md`: dudas y decisiones pendientes. **No inventar respuestas**; si algo depende de una duda abierta, indicarlo y actualizar este documento.
- `docs/03-definicion-funcional.md` y `docs/04-copias-seguridad.md`.

## Reglas que no se saltan

1. **En la base de datos de Aniwin (`.MDB`) solo se AÑADEN líneas de TEXTO** (sin código, cantidad ni precio) al final de albaranes **pendientes**, desde `escritura_aniwin.py`, con Aniwin cerrado, copia de seguridad previa y `permitir_escritura = si`. Nunca se escriben artículos, cantidades, precios ni la cabecera, y nunca se modifica ni borra lo que no escribió el programa: una línea de artículo cambia 5 tablas (totales, stock, riesgo del cliente) y eso lo hace Aniwin cuando B pone el código. Decidido con el usuario el 04/12/2026 tras comparar copias (ver `docs/07-escritura-aniwin.md`).
2. **Nunca subir datos reales** de clientes: nombres, direcciones, teléfonos, correos, nº de albarán. Usar `XXXX` y `Nombre cliente`. Esto incluye tests, ejemplos, docs y mensajes de commit.
3. **Nunca subir** `config.ini`, copias de `.mdb`/`.accdb`, logs ni credenciales de Google (ya están en `.gitignore`).
4. Probar siempre sobre una **copia** de la base de datos, nunca sobre el archivo original.
5. **No usar librerías no oficiales** para leer Google Keep (por ejemplo `gkeepapi`). Keep solo tiene API oficial con Workspace; con cuenta personal se usará Tasks, Gmail o Sheets.
6. Las notas que no se puedan interpretar **no se descartan**: van a la carpeta de errores y se registran en el log.
7. **No leer, abrir, copiar ni mostrar nada de `credentials/`** (`service_account.json` y cualquier otro archivo de credenciales). Está en `.gitignore` y bloqueada en `.claude/settings.json`. Si hay que probar la conexión, el script lee esos archivos él solo; Claude nunca ve su contenido. Tampoco con `cat`, `type` ni otro comando de terminal.

## Hechos técnicos que condicionan el código

- Aniwin 4.3; base de datos `C:\AniwinNET\FERNANDO .MDB` (posible espacio antes de `.MDB`, sin confirmar).
- Access de 64 bits, así que Python de **64 bits**. Entorno de ejecución: Windows.
- Cada línea de descripción de Aniwin admite **90 caracteres** (`max_chars_linea` en la configuración).
- Cabecera de albaranes de cliente en `caalcl` y líneas en `lialcl` (clave: serie + nº + línea). `caalpr` es de proveedor y está vacía. Clientes en `cliente`, artículos en `articu`. Mapa completo en `docs/01-hechos-confirmados.md`.
- El archivo `esquema_aniwin.txt` (estructura exportada) no se sube al repositorio.
- Las notas las crea la habilidad `crear-albaran` de Gemini: cabecera en una línea (`Fecha: … Hora: … Albarán: … Cliente: … Vehículo: …`) y tres secciones (`Trabajos y recambios`, `Informe técnico`, `Recomendaciones`) con viñetas `• ` y códigos de artículo opcionales entre corchetes. `parser.py` clasifica las secciones por palabras clave para tolerar notas antiguas.

## Estructura

```
src/albaranes/parser.py   Extrae datos de la nota
src/albaranes/wrap.py     Ajusta texto a 90 caracteres
src/albaranes/backup.py   Copias del .MDB (con comprobación de archivo en uso); python -m albaranes.backup
src/albaranes/comparar_mdb.py      Compara dos copias del .MDB (qué cambia Aniwin al guardar)
scripts/copia_aniwin.bat  Lanzador de la copia diaria para el Programador de tareas
src/albaranes/main.py     Ejecución principal: Keep (o carpeta de .txt) -> un archivo por albarán
src/albaranes/keep_formato.py      Formato y estadísticas de notas de Keep, con contenido oculto
src/albaranes/aniwin_lectura.py    Consultas de solo lectura a Aniwin (estado del albarán, serie del año)
src/albaranes/escritura_aniwin.py  ÚNICO módulo que escribe en Aniwin: añade líneas de texto y deshace
src/albaranes/diagnostico_estado.py  Diagnóstico de estados y numeración de albaranes
src/albaranes/monitorizacion.py   Aviso de errores a Sentry (opcional, sin datos de clientes)
tests/                    Pruebas con pytest
examples/                 Notas de ejemplo anonimizadas
```

## Comandos

```
pip install -r requirements.txt
python -m pytest -q                      # tests
python -m albaranes.main --dry-run       # simulación, no mueve ni escribe archivos
python -m albaranes.main --comprobar-aniwin   # Keep -> salida/albaran_NNNN.txt, comprobando el albarán en una copia del .MDB
python -m albaranes.main --escribir-aniwin    # además añade las líneas en Aniwin (permitir_escritura = si)
python -m albaranes.main --deshacer A6 NNNN   # quita lo que escribió el programa en ese albarán
python -m albaranes.backup --verificar   # copia de seguridad del .MDB
python -m albaranes.comparar_mdb antes.mdb despues.mdb   # qué cambia Aniwin al guardar
python -m albaranes.monitorizacion      # envía un error de prueba a Sentry ([sentry] dsn en config.ini)
```

## Estilo

- Python 3.10 o superior; tipado con anotaciones; biblioteca estándar siempre que sea posible.
- Cada función nueva con su test. Los tests no pueden depender de datos reales ni de Access instalado.
- Comentarios y mensajes de log en español, claros para alguien con nivel técnico intermedio: el mantenimiento lo hará una persona que no es desarrolladora de Python.
- Cambios de comportamiento → actualizar `docs/` y, si cierran una duda, moverla de `02-aspectos-abiertos.md` a `01-hechos-confirmados.md`.

## Git

- Commits en español, en imperativo y descriptivos.
- Rama principal: `main`.
