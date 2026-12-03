# Guía: acceder a la API de Google Keep (Workspace) con cuenta de servicio

**Estado:** no probada. La [guía oficial](https://developers.google.com/workspace/keep/api/guides) no indica qué edición de Workspace incluye la API, y la cuenta es **Business Starter**. El paso 5 es la prueba real. Si falla, el plan B es Google Tasks o Gmail (duda 2).

**Requisitos:** acceso de administrador en [admin.google.com](https://admin.google.com) (confirmado). El usuario A dicta con la misma cuenta Starter (duda 1b, decidido) y Gemini crea la nota en su Keep (duda 1c, probado).

## Qué se intentó antes y por qué se cambió

1. **OAuth de usuario (cliente de escritorio):** el inicio de sesión falla con `Error 400: invalid_scope` ("Some requested scopes cannot be shown: keep.readonly"). Google Cloud tampoco deja registrar el ámbito de Keep en *Acceso a los datos* (lo rechaza como no válido), y la entrada de delegación con el ID de cliente OAuth, ya creada y comprobada, no lo arregló en más de un día. Los ámbitos de Keep parecen concederse solo por delegación en todo el dominio con cuenta de servicio, que es el método que documenta Google para esta API.
2. **Cuenta de servicio:** la organización tenía activa la política `iam.managed.disableServiceAccountKeyCreation`. Se desactivó **solo en el proyecto** y **solo el tiempo necesario** para crear la clave; después se restauró. Las claves ya creadas siguen valiendo.

## Dónde van las credenciales

- Carpeta `credentials/` dentro del proyecto, **ignorada por git** (`.gitignore`) y **bloqueada para lectura** en `.claude/settings.json`.
- Contiene `service_account.json`, la clave de la cuenta de servicio. **Equivale a una contraseña permanente.**
- Nunca copiar su contenido a `config.ini`, a documentos, a commits ni a chats.
- Antes de cada `git add`, comprobar con `git status` que `credentials/` no aparece.
- Si se filtra: eliminar la clave en Google Cloud (*IAM y administración → Cuentas de servicio → Claves*) y borrar la entrada de delegación en la consola de administración.

## Pasos

### Hechos
1. Proyecto creado en Google Cloud y **Google Keep API** habilitada.
2. Cuenta de servicio `albaranes-lector` creada, sin roles.
3. Clave JSON creada y guardada en `credentials/service_account.json`.
4. Política de claves de cuentas de servicio **restaurada** en el proyecto.

### 5. Autorizar la delegación en todo el dominio
1. [admin.google.com](https://admin.google.com) → *Seguridad → Acceso y control de datos → Controles de la API → Administrar la delegación en todo el dominio*.
2. *Añadir nuevo*:
   - **ID de cliente:** el **ID único** de la cuenta de servicio (número largo de unos 21 dígitos; está en Google Cloud, en *Cuentas de servicio → albaranes-lector → Detalles*). No es el ID de cliente OAuth que acaba en `.apps.googleusercontent.com`.
   - **Ámbito de OAuth:** `https://www.googleapis.com/auth/keep.readonly`
3. *Autorizar*. Puede tardar unos minutos.

Con solo lectura el script **no puede modificar ni borrar** notas.

### 6. Indicar qué cuenta se lee
En `config.ini`, bloque `[google-keep]`:

```ini
[google-keep]
service_account_file = credentials/service_account.json
usuario = <correo de la cuenta Starter con la que dicta el usuario A>
```

El correo real va **solo** en `config.ini` (ignorado por git), nunca en `config.example.ini`.

### 7. Prueba mínima
```
python -m albaranes.keep_prueba            # nº de notas y cuántas empiezan por "Albarán"
python -m albaranes.keep_prueba --titulos  # además, hasta 10 títulos en tu pantalla
```

Por privacidad, por defecto no se muestran títulos (pueden llevar nombres de clientes). Si compartes el resultado, no pegues nombres reales.

| Resultado | Qué significa |
| --- | --- |
| Lista de notas | La API funciona en Starter. Seguimos con el parser. |
| `unauthorized_client` o `invalid_scope` | Falta o está mal la entrada de delegación (paso 5): ID distinto del ID único, ámbito mal escrito o sin autorizar. |
| Error `403`, `404` o API no disponible | Probable limitación de la edición. Plan B: Tasks o Gmail. |

## Limpieza posterior

- Si todo funciona, eliminar la entrada de delegación del **cliente OAuth** `albaranes-escritorio` (ya no se usa) y el propio cliente en Google Cloud.
- Quitar el rol *Administrador de políticas de la organización* que se concedió temporalmente.
