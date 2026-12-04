# Copias de seguridad de la base de datos de Aniwin

Se hacen copias periódicas para poder recuperar la base de datos si se produce cualquier error. Las cifras son una **propuesta** por validar con el usuario B.

| Aspecto | Propuesta |
| --- | --- |
| Qué se copia | `C:\AniwinNET\FERNANDO .MDB` (confirmar si Aniwin necesita más archivos). |
| Cuándo | Una copia diaria automática y una extra antes de cada importación. |
| Dónde | Carpeta distinta de la de Aniwin, con fecha y hora en el nombre (`FERNANDO_AAAA-MM-DD_HHMM.mdb`), y una segunda ubicación fuera del equipo (disco externo o nube). |
| Retención | Las 10 últimas copias (aunque sean del mismo día), la última de cada uno de los 30 últimos días con copia y la más antigua de cada mes (12 meses). Así las copias de antes de cada escritura no desplazan a las diarias. |
| Archivo en uso | Si existe `.ldb`/`.laccdb`, Aniwin está en uso: se reintenta más tarde. |
| Verificación | Comprobar que la copia existe y que su tamaño coincide con el original. Antes de poner en marcha, hacer una prueba real de restauración. |
| Pruebas | Siempre sobre una copia, nunca sobre el archivo original. |

Implementado en `src/albaranes/backup.py`.

## Cómo se ejecuta

```
python -m albaranes.backup --verificar
```

1. Si Aniwin está abierto (existe el `.ldb`), **no copia** y termina con código 3: se reintenta en la siguiente ejecución.
2. Copia el `.MDB` a `carpeta_copias` con fecha y hora en el nombre y comprueba el tamaño.
3. Con `--verificar`, abre la copia en solo lectura y cuenta los albaranes: si no se abre, la copia no sirve y se avisa.
4. Borra las copias antiguas según la retención.
5. Si `carpeta_copias_externa` tiene valor, duplica la copia allí.

Todo queda en `logs\copias.log`.

**Probado el 04/12/2026** en el equipo del usuario, sobre una copia de trabajo de la base de datos: copia creada y verificada (se abre en solo lectura y cuenta los albaranes). Después se probó el lanzador `scripts\copia_aniwin.bat` sin entorno virtual y con segunda ubicación en un NAS de la red: funciona. Falta programarla y hacer la prueba de restauración.

## Copia antes de escribir en Aniwin

`python -m albaranes.main --escribir-aniwin` hace **la misma copia** antes de escribir: local, verificada, con limpieza y duplicada en la segunda ubicación. Diferencia: si la segunda ubicación falla (por ejemplo, el NAS está apagado), solo avisa y sigue, porque la copia local verificada basta para deshacer; en la copia diaria, ese fallo es un error. Si la copia local falla o no se puede abrir, no se escribe nada.

## Programarla a diario (Programador de tareas de Windows)

El archivo `scripts\copia_aniwin.bat` lanza la copia **sin necesidad de activar ningún entorno virtual**: usa el Python de `.venv` si existe y, si no, el lanzador `py` de Windows o `python`. No hace falta instalar el proyecto con pip; para `--verificar` sí hace falta `pyodbc` en ese Python (`py -m pip install pyodbc`). Para programarla a las 21:00, con Aniwin ya cerrado (la jornada más larga acaba a las 19:30), abre una consola de Windows (`cmd`) y ejecuta, cambiando la ruta por la de la carpeta del proyecto:

```
schtasks /create /tn "Copia Aniwin" /sc daily /st 21:00 /tr "\"C:\ruta\albaranes-aniwin\scripts\copia_aniwin.bat\""
```

Para probarla en el momento: `schtasks /run /tn "Copia Aniwin"`. El equipo tiene que estar encendido a esa hora; si no suele estarlo, elige otra hora en la que Aniwin esté cerrado.

**Antes de fiarse de las copias, hacer una prueba real de restauración** sobre otro equipo o carpeta (pasos de abajo).

## Cómo recuperar

1. Cerrar Aniwin en todos los equipos.
2. Renombrar el archivo actual (no borrarlo).
3. Copiar la copia elegida a la misma carpeta con el nombre original.
4. Abrir Aniwin y revisar los últimos albaranes.
5. Repetir las notas posteriores a la copia; el log indica cuáles son.
