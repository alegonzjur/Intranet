# Descargar el listín en Excel: diseño

Fecha: 2026-12-18 · Estado: pendiente de aprobación
Amplía `2026-12-17-gestion-listin-design.md` (§4.5, Cargar Excel).

## 1. Para qué

Que administración pueda descargar el listín vigente, hacer varios cambios de
golpe en Excel y volver a cargarlo, sin trabajar con copias antiguas.

## 2. Objetivos, no objetivos y anti-objetivos

**Objetivos**
- Botón **Descargar Excel** en la pestaña *Cargar Excel*.
- Fichero con la misma forma que el modelo `docs/TotalDistribuciones.xlsx`.

**No objetivos**
- Guardar ficheros en el servidor o mantener un historial de versiones.
- Borrar contactos por no estar en el Excel (sigue como en el diseño anterior).
- Conservar el resaltado amarillo, las notas fuera de las nueve columnas o
  cualquier otro formato puesto a mano: el listín no guarda esa información.
- Detectar que dos personas editan a la vez. La revisión previa a confirmar
  muestra los cambios.

**Anti-objetivos**
- Que descargar y volver a cargar sin tocar nada proponga algún cambio.
- Que alguien sin sesión de administración pueda descargar el listín completo.
- Que se pierdan en silencio cambios hechos en una pestaña que no se carga.

## 3. Enfoques

| Opción | Pros y contras |
|---|---|
| **A. Generarlo al momento desde la base de datos** | **Elegida por el usuario.** Siempre al día, también con los cambios manuales. No conserva formato puesto a mano |
| B. Guardar el último fichero subido | Conserva el aspecto, pero queda anticuado tras cualquier alta o edición manual |

## 4. El fichero

- Nombre: `listin_AAAA-MM-DD.xlsx`.
- Primera pestaña **Completo**, con todos los contactos. Es la única que se carga.
- Después, una pestaña por sede con sus contactos. Con los datos actuales:
  Bormujos, Paseo de La Habana y Ciempozuelos. Una sede nueva obtiene su
  pestaña; los contactos sin sede solo salen en *Completo*.
- Columnas, en el orden del modelo: Nombre, Apellidos, Tipo, Sede,
  Departamento, Cargo, Despacho, Teléfono, Extensión.
- Orden: agrupados por sede, con las sedes por orden de aparición en el listín,
  y dentro de cada una por orden de alta (`id`).
- Aspecto del modelo: Aptos Narrow 11, cabecera con borde fino y sin negrita,
  anchos de columna equivalentes y autofiltro en *Completo*.
- Teléfono y extensión: número si son solo dígitos sin cero inicial (máximo 15);
  si no, texto. Ningún valor se interpreta como fórmula.
- **Pestañas de sede protegidas contra escritura, sin contraseña** (propuesta,
  no está en el modelo): solo se carga *Completo*, así que lo que se editara en
  ellas se perdería sin aviso.

## 5. Interfaz

En *Cargar Excel*, antes del selector de fichero:

    1. Descarga el listín actual     [Descargar Excel]
    2. Edita la pestaña «Completo» y guarda el fichero
    3. Súbelo con los cambios        [Elegir fichero] [Analizar]

Si la sesión ha caducado, se vuelve a pedir la contraseña. La carga, la
revisión y la confirmación no cambian.

## 6. Carga inicial

Se hace con la carga existente, subiendo el Excel actual. No necesita código.

## 7. Pruebas

- Sin sesión responde 401.
- Pestañas, columnas, orden y protección correctos; también con el listín
  vacío, contactos sin sede y nombres de sede no válidos como pestaña.
- Ida y vuelta: volver a cargar lo descargado da 0 nuevos y 0 conflictos.
- Conserva ceros iniciales, prefijos `+34` y textos que empiezan por `=`.

## 8. A criterio de quien lo construya

Nombre de la ruta, organización del código y textos menores. Sin dependencias
nuevas: `openpyxl` ya está instalado. Sin cambios en la base de datos.
