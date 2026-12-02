# Guía: activar la API de Google Keep (Workspace)

**Estado:** no probada. La [guía oficial](https://developers.google.com/workspace/keep/api/guides) no indica qué edición de Workspace la incluye, y la cuenta es **Business Starter**. El paso 6 es la prueba real. Si falla, el plan B es Google Tasks (duda 2).

**Requisitos:** acceso de administrador en [admin.google.com](https://admin.google.com) (confirmado) y saber con qué cuenta dicta el usuario A (duda 1b).

Todas las credenciales que se generen **no se suben nunca al repositorio** (ver `.gitignore`).

## Pasos

### 1. Crear un proyecto en Google Cloud
1. Entrar en [console.cloud.google.com](https://console.cloud.google.com) con la cuenta de administrador.
2. Crear un proyecto nuevo, por ejemplo `albaranes-taller`.

### 2. Activar la API de Keep
1. Menú *APIs y servicios → Biblioteca*.
2. Buscar **Google Keep API** y pulsar *Habilitar*.

### 3. Crear una cuenta de servicio
1. *APIs y servicios → Credenciales → Crear credenciales → Cuenta de servicio*.
2. Nombre: `albaranes-lector`. No hace falta asignarle roles.
3. Abrir la cuenta creada, ir a *Claves → Agregar clave → Crear clave nueva → JSON*.
4. Se descarga un archivo `.json`. Guardarlo en una carpeta segura **fuera del repositorio** (por ejemplo `C:\albaranes\credenciales\`).
5. Anotar el **ID de cliente** (número largo) de la cuenta de servicio. Está en sus detalles.

> Si el proyecto no deja crear claves, puede ser una política de la organización que lo bloquea. Se resuelve desde la consola de administración, pero conviene avisarme antes de tocar políticas.

### 4. Autorizar la delegación en todo el dominio
1. Entrar en [admin.google.com](https://admin.google.com).
2. *Seguridad → Acceso y control de datos → Controles de la API → Administrar la delegación en todo el dominio*.
3. *Añadir nuevo* e introducir:
   - **ID de cliente:** el del paso 3.
   - **Ámbito de OAuth:** `https://www.googleapis.com/auth/keep.readonly` (solo lectura).
4. Guardar. Puede tardar unos minutos en aplicarse.

Con solo lectura el script **no puede modificar ni borrar** notas. Si más adelante se quisiera marcar notas como procesadas, habría que valorar el ámbito `keep`, que sí permite escribir.

### 5. Indicar qué cuenta se lee
La cuenta de servicio actúa "en nombre de" un usuario. **Decidido:** es la misma cuenta Starter con la que dicta el usuario A y con la que se accede a la API. Su correo irá en `config.ini`, nunca en el repositorio.

Antes de seguir, haz la prueba de la duda 1c: con esa cuenta, dictar un albarán de prueba a Gemini y comprobar que la nota aparece en [keep.google.com](https://keep.google.com) con esa misma cuenta.

### 6. Prueba mínima
Cuando tengas el JSON y el correo, me lo cuentas (sin enviarme el contenido del JSON) y preparo un script de prueba que **solo lista los títulos de las notas**. Resultados posibles:

| Resultado | Qué significa |
| --- | --- |
| Lista de notas | La API funciona en Starter. Seguimos con el parser. |
| Error de permisos (`403`) | Delegación mal configurada o API no incluida. Se revisa el paso 4. |
| Error de API no disponible | Probable limitación de la edición. Plan B: Tasks. |

## Seguridad

- El JSON de la cuenta de servicio equivale a una contraseña. No compartirlo por correo ni subirlo a ningún sitio.
- Si se filtra, eliminar la clave en Google Cloud y revocar la delegación en la consola de administración.
- Aunque la delegación es "de todo el dominio", el script solo pedirá la cuenta indicada y solo con permiso de lectura.
