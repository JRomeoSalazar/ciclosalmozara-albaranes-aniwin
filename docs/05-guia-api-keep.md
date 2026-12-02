# Guía: activar la API de Google Keep (Workspace) con OAuth

**Estado:** no probada. La [guía oficial](https://developers.google.com/workspace/keep/api/guides) no indica qué edición de Workspace incluye la API, y la cuenta es **Business Starter**. El paso 7 es la prueba real. Si falla, el plan B es Google Tasks (duda 2).

**Requisitos:** acceso de administrador en [admin.google.com](https://admin.google.com) (confirmado). El usuario A dicta con la misma cuenta Starter (duda 1b, decidido) y Gemini crea la nota en su Keep (duda 1c, probado).

## Por qué OAuth y no cuenta de servicio

La organización tiene activa la política `iam.managed.disableServiceAccountKeyCreation`, que impide crear claves de cuentas de servicio. Es una medida de seguridad por defecto de Google. En lugar de desactivarla, se usa un **ID de cliente OAuth de escritorio**: el usuario inicia sesión una vez, autoriza solo lectura y el permiso se puede revocar cuando se quiera.

## Dónde van las credenciales

- Carpeta `credentials/` dentro del proyecto, **ignorada por git** (`.gitignore`) y **bloqueada para lectura** en `.claude/settings.json`.
- Contiene `client_secret.json` (lo descarga Google Cloud) y, tras el primer inicio de sesión, `token.json`.
- Nunca copiar su contenido a `config.ini`, a documentos, a commits ni a chats.
- Antes de cada `git add`, comprobar con `git status` que `credentials/` no aparece.

## Pasos

### Hechos
1. Proyecto creado en Google Cloud.
2. **Google Keep API** habilitada en el proyecto.
3. Pantalla de consentimiento OAuth configurada como **Interna** (solo cuentas de la organización; el permiso no caduca a los 7 días).
4. ID de cliente OAuth de tipo **Aplicación de escritorio** creado y `client_secret.json` guardado en `credentials/`.

(Se creó también una cuenta de servicio, sin clave. No se usa y puede eliminarse.)

### 5. Dar permiso de solo lectura a la app
1. Google Cloud → *Google Auth platform → Acceso a los datos* (en la versión antigua, *Pantalla de consentimiento de OAuth → Ámbitos*).
2. *Agregar o quitar ámbitos* → *Agregar ámbitos manualmente* y pegar `https://www.googleapis.com/auth/keep.readonly`.
3. *Agregar a la tabla* → *Actualizar* → *Guardar*.

Con solo lectura, el script **no puede modificar ni borrar** notas.

### 6. Marcar la app como de confianza (si hace falta)
En [admin.google.com](https://admin.google.com): *Seguridad → Acceso y control de datos → Controles de la API → Administrar el acceso de terceros*. Si Google bloquea la app al iniciar sesión, añadirla por su ID de cliente y permitir el acceso. Este paso solo se hace si el 7 falla por permisos.

### 7. Prueba mínima
El script `src/albaranes/keep_prueba.py` **solo lee**. Desde la carpeta del proyecto, con el entorno virtual activo y `pip install -r requirements.txt` hecho:

```
python -m albaranes.keep_prueba            # resumen: nº de notas y cuántas empiezan por "Albarán"
python -m albaranes.keep_prueba --titulos  # además, muestra hasta 10 títulos en tu pantalla
```

La primera vez abre el navegador: iniciar sesión con la cuenta Starter y aceptar el permiso de solo lectura. Por privacidad, por defecto no se muestran títulos (pueden llevar nombres de clientes); si compartes el resultado, no pegues nombres reales. Resultados posibles:

| Resultado | Qué significa |
| --- | --- |
| Lista de notas | La API funciona en Starter. Seguimos con el parser. |
| Error de acceso bloqueado | Falta el paso 6. |
| Error `403` o API no disponible | Probable limitación de la edición. Plan B: Tasks. |

## Seguridad

- `client_secret.json` y `token.json` equivalen a credenciales. No compartirlos ni subirlos a ningún sitio.
- Si se filtran: eliminar el cliente OAuth en Google Cloud y revocar el acceso de la app en la cuenta de Google (*Seguridad → Acceso de terceros*).
- Las reglas de `.claude/settings.json` impiden que Claude Code lea esa carpeta con sus herramientas de lectura. No bloquean un comando de terminal que lea el archivo: no usar la terminal de Claude Code para abrirlo.
