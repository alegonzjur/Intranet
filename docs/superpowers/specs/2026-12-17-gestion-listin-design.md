# Gestión del listín desde `/listin`: diseño

Fecha: 2026-12-17 · Estado: pendiente de aprobación

## 1. Para qué

Hoy el listín solo se actualiza ejecutando `app/importar_listin_v2.py` en el
servidor, que borra la tabla entera y la recarga desde un Excel. Queremos que
la persona encargada lo mantenga desde el navegador, en la propia página
`/listin`: dar de alta contactos a mano, cargar un Excel sin perder lo que ya
hay y editar contactos, con avisos claros para no meter duplicados.

La intranet solo es accesible desde la red corporativa y es de uso
exclusivamente laboral.

## 2. Objetivos, no objetivos y anti-objetivos

**Objetivos**
- Botón **Actualizar contactos** en `/listin` que abre una ventana con tres
  pestañas: *Nuevo contacto*, *Cargar Excel* y *Editar contacto*.
- Acceso protegido con una contraseña única de administración guardada en `.env`.
- Detección de duplicados en dos niveles (ver §4).
- Mensajes finales: «Contacto añadido correctamente», «Contacto editado
  correctamente», «X contactos cargados correctamente».

**No objetivos**
- Borrar contactos (ni a mano ni por ausencia en el Excel).
- Usuarios individuales, roles o integración con el directorio activo.
- Limitar intentos de login (red interna, una sola contraseña).
- Modificar `app/importar_listin_v2.py`: se mantiene para recargas completas.

**Anti-objetivos (sería un fracaso aunque funcione)**
- Que quien solo consulta el listín vea cambiado su uso de la tabla o los filtros.
- Que una carga de Excel deje el listín a medias: o se aplica entera o nada.
- Que se cuele un contacto idéntico a otro existente por una diferencia de
  mayúsculas, acentos o espacios.
- Que alguien sin la contraseña pueda modificar datos (incluida la API existente).

## 3. Enfoque elegido

Se consideraron tres formas:

| Opción | Resumen | Por qué no / por qué sí |
|---|---|---|
| **A. Ventana emergente en `/listin` + JavaScript que llama a rutas JSON** | Todo ocurre sobre el listín; los avisos son diálogos dentro de la ventana | **Elegida.** Es lo pedido (botón en `/listin`) y el flujo Sí / Examinar / Continuar / Descartar encaja de forma natural sin perder lo rellenado |
| B. Página aparte `/listin/admin` | Mismo flujo en otra página | Saca al usuario de `/listin`, que es donde se pidió |
| C. Formularios clásicos sin JavaScript | Cada paso es una recarga | Los diálogos y la tabla de decisiones del Excel quedan toscos y obliga a guardar estado intermedio en el servidor |

Tecnología: la del proyecto. FastAPI + Jinja2 + JavaScript sin frameworks ni
dependencias de frontend. Estilo visual coherente con `app/static/sty_ind.css`.

## 4. Reglas de negocio

### 4.1 Normalización para comparar
Dos valores se consideran iguales si lo son tras: quitar espacios al principio
y al final, reducir espacios internos múltiples a uno, ignorar mayúsculas y
quitar acentos/diacríticos. `NULL` y cadena vacía son lo mismo. La
normalización **solo se usa para comparar**; se guarda lo que escribió el
usuario (recortado de espacios en los extremos, y vacío → `NULL` en
extensión y teléfono como hace hoy el importador).

Campos que entran en la comparación completa: nombre, apellidos,
tipo_personal, sede, despacho, departamento, cargo, extension, telefono
(no `id` ni `fecha_creacion`).

### 4.2 Dos niveles
- **Mismo nombre**: coinciden nombre y apellidos (normalizados). No impide
  guardar; solo avisa.
- **Repetido**: coinciden los nueve campos (normalizados). **Nunca** se guarda.

### 4.3 Nuevo contacto (pestaña 1)
1. Formulario con los nueve campos. Obligatorios: nombre, apellidos, tipo
   (desplegable PDI/PAS). Sede: campo de texto con sugerencias de las sedes
   existentes (`<datalist>`), admite una nueva. Cada campo limita su
   longitud a la de su columna en la base de datos.
2. Al pulsar **Guardar**:
   - Si no hay nadie con el mismo nombre → se guarda.
   - Si lo hay → diálogo *«Ya existe un contacto con ese nombre y apellidos,
     ¿Desea continuar?»* con **Sí** y **Examinar contacto**.
     - **Sí** → comprobación completa: si está repetido, mensaje *«El
       contacto está repetido»* y no se guarda (el formulario conserva los
       datos para corregirlos); si no, se guarda.
     - **Examinar contacto** → se muestran los datos de todos los contactos
       con ese nombre, junto a lo que se está introduciendo, con
       **Continuar** (igual que *Sí*) y **Descartar** (cierra el diálogo y
       limpia el formulario; no se guarda nada).
3. Éxito → *«Contacto añadido correctamente»*.

### 4.4 Editar contacto (pestaña 3)
1. Buscador por nombre/apellidos/departamento; lista de resultados mostrando
   nombre, apellidos, sede y despacho para distinguir homónimos.
2. Al elegir uno, el mismo formulario de 4.3 relleno con sus datos.
3. Al guardar: si queda idéntico a **otro** contacto → *«El contacto está
   repetido»* y no se guarda. No se muestra el aviso de mismo nombre (el
   propio contacto ya lo tiene). Si no hubo cambios, se informa y no se toca
   la base de datos.
4. Éxito → *«Contacto editado correctamente»*.

### 4.5 Cargar Excel (pestaña 2)
Formato: el mismo que `importar_listin_v2.py` (columnas Nombre, Apellidos,
Tipo, Sede, Despacho, Departamento, Cargo, Extensión, Teléfono) y la misma
limpieza (quitar `.0` final en extensión/teléfono numéricos, vacíos → `NULL`,
descartar filas sin nombre o sin apellidos). Se aceptan `.xlsx`.

**Paso 1, analizar** (no guarda nada). Cada fila se clasifica:

| Caso | Tratamiento |
|---|---|
| Sin nadie con el mismo nombre | **Nuevo**: se añadirá |
| Idéntica a un contacto existente | **Omitida** |
| Mismo nombre, algún campo distinto | **Conflicto**: decide el usuario |
| Fila sin nombre o sin apellidos | **Ignorada** |
| Idéntica a otra fila anterior del mismo Excel | **Omitida** |
| Mismo nombre que otra fila del Excel pero distinta | Cada una se clasifica por separado frente a la base de datos (son homónimos) |
| Algún campo supera la longitud de su columna | **Ignorada**, indicando fila y campo |

El tipo se acepta tal como venga en el Excel, igual que hace hoy el
importador (el formulario manual sí limita a PDI/PAS). Tamaño máximo del
fichero: 5 MB.

Si falta alguna columna obligatoria o el fichero no se puede leer, se muestra
el error y no se continúa.

**Paso 2, revisar.** Resumen: *«N nuevos · M ya estaban en el listín · K
con cambios · I filas ignoradas»*. Los conflictos se muestran en una tabla:
datos actuales frente a los del Excel, con los campos que cambian
resaltados. Por fila se elige **Actualizar** (por defecto), **Añadir como
nuevo** o **Descartar**. Si hay varios contactos existentes con ese nombre,
al elegir *Actualizar* se indica cuál (por defecto, el que tenga más campos
iguales).

**Paso 3, confirmar.** Se aplica todo en **una sola transacción**. Antes de
escribir, el servidor vuelve a comprobar cada fila (la base de datos pudo
cambiar entre el análisis y la confirmación): las que ya estén repetidas se
omiten sin error. Una actualización que dejara un contacto idéntico a otro
también se omite. Éxito → *«X contactos cargados correctamente»*, con X =
añadidos + actualizados.

### 4.6 Tras cualquier éxito
Se muestra el mensaje, se cierra la ventana y se recarga `/listin`
conservando los filtros de la URL.

## 5. Acceso

- Nuevas variables en `.env` (y en `.env.example` sin valores reales):
  `ADMIN_PASSWORD` y `SECRET_KEY` (para firmar la cookie de sesión).
- **Actualizar contactos** pide la contraseña si no hay sesión. Si es correcta
  se guarda una sesión en cookie firmada (`SessionMiddleware` de Starlette)
  que caduca a las **8 horas**. Comparación de contraseña en tiempo constante
  (`secrets.compare_digest`).
- Dentro de la ventana, un enlace **Cerrar sesión de administración**.
- Todas las rutas que escriben exigen sesión; sin ella responden 401 y la
  interfaz vuelve a pedir la contraseña.
- Si `ADMIN_PASSWORD` o `SECRET_KEY` faltan en `.env`, la aplicación no arranca
  y lo dice claramente (mejor que arrancar sin protección).

## 6. Cambios en lo existente

- `POST /contactos/` pasa a exigir sesión de administración y aplica la misma
  regla de repetido.
- Se eliminan las rutas de depuración `/debug-connection`, `/test-db`,
  `/check-tables` y `/check-model`, que exponen datos de la base de datos.
- `/listin` y los filtros funcionan igual para quien no tiene sesión.
- Nuevas dependencias en `requirements.txt`: `python-multipart` (subida de
  ficheros) e `itsdangerous` (cookie de sesión).

## 7. Restricciones

- Python 3.11, PostgreSQL, entorno conda `intranet` (`environment.yml`).
- Estructura de la tabla tal como está en `sql/01_estructura.sql` y
  `app/models.py`. No hace falta cambiarla.
- Interfaz en español.
- Sin acceso a internet garantizado en los puestos: nada de CDNs ni
  librerías de frontend externas.

## 8. Lo que queda a criterio de quien lo construya

- Nombres exactos de rutas y forma de los JSON.
- Organización del código (por ejemplo, un módulo para normalizar/comparar y
  otro para leer el Excel; la lógica de limpieza puede copiarse del script
  sin modificar el script).
- Cómo se conserva el resultado del análisis entre el paso 1 y el 3 (en el
  navegador, reenviando las filas al confirmar, es lo más simple; el servidor
  vuelve a validar).
- Estilo concreto de la ventana y los diálogos, dentro del aspecto actual.
- Cómo se montan las pruebas automáticas (lógica pura y rutas).
