# Eliminar contacto desde `/listin`: diseño

Fecha: 2026-12-18 · Estado: aprobado
Amplía `2026-12-17-gestion-listin-design.md`, que dejaba el borrado manual fuera de alcance.

## 1. Para qué

Que administración pueda dar de baja desde la web a quien ya no debe estar en el listín.

## 2. Objetivos, no objetivos y anti-objetivos

**Objetivos**
- Pestaña **Eliminar contacto** junto a las de nuevo, cargar y editar.
- La revisión del Excel muestra los nombres de los contactos nuevos, para
  detectar a quien vuelva por un fichero descargado antes de su baja.

**No objetivos**
- Papelera, historial o recuperación de contactos.
- Borrado múltiple, o por no estar en el Excel.

**Anti-objetivos**
- Que un Intro accidental borre a alguien.
- Que se confunda a dos personas con el mismo nombre.

## 3. Enfoques

| Opción | Pros y contras |
|---|---|
| **A. Borrado definitivo con confirmación** | **Elegida por el usuario.** Sencillo y no conserva datos de quien ya no está. Un error se corrige dando de alta de nuevo |
| B. Ocultar y poder restaurar | Recuperable, pero cambia la base de datos, pide otra pantalla y un plazo de conservación |

## 4. Comportamiento

1. Misma búsqueda que en *Editar contacto*, con sede y despacho en los resultados.
2. Al elegir uno: «¿Eliminar a Ana García López?», «Esta acción no se puede
   deshacer.» y sus nueve datos, con **Cancelar** (con el foco) y **Eliminar** (rojo).
3. Éxito: «Contacto eliminado correctamente» y recarga conservando los filtros.
4. Si ya no existe: «El contacto ya no existe» y se repite la búsqueda.
5. Exige sesión de administración. Si ha caducado, pide la contraseña y
   continúa; si se cancela, no se borra nada.

## 5. Plan

- [x] Tests: 401, borra solo el indicado, 404 si no existe, la carga de Excel
      omite una actualización sobre un contacto eliminado, elementos en la página
- [x] `gestion.eliminar(db, contacto_id) -> None` (lanza `NoEncontrado`) y
      `DELETE /api/contactos/{contacto_id}` (204 / 404)
- [x] Pestaña, confirmación y lista de nuevos en la revisión del Excel
- [x] Todos los tests y prueba en navegador con base de datos temporal

El usuario hace los commits. Sin dependencias nuevas ni cambios en la base de datos.
