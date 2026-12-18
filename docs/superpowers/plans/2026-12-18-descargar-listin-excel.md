# Descargar el listín en Excel: plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans.

**Goal:** Descargar desde «Cargar Excel» el listín vigente con la forma de `docs/TotalDistribuciones.xlsx`.

**Architecture:** `app/listin_excel_salida.py` genera el `.xlsx` en memoria con openpyxl; una ruta de `app/rutas_gestion.py` lo sirve con sesión de administración y el JS de la ventana lo descarga.

**Tech Stack:** FastAPI, SQLAlchemy, openpyxl, JavaScript sin dependencias.

**Spec:** `docs/superpowers/specs/2026-12-18-descargar-listin-excel-design.md`

## Global Constraints

- El usuario hace los commits y pushes.
- Sin dependencias nuevas, sin cambios en la base de datos, mensajes en español.
- Columnas: Nombre, Apellidos, Tipo, Sede, Departamento, Cargo, Despacho, Teléfono, Extensión.
- Los tests usan datos inventados, nunca los del Excel real.

## Review Focus

1. Sede con caracteres no válidos o más de 31 caracteres: la descarga funciona.
2. Misma sede con distintas mayúsculas o acentos: una sola pestaña.
3. Textos como `=1+1`, `0123`, `+34 …` o `N/A`: vuelven iguales al recargar.
4. Caracteres de control pegados en un campo: no provocan un error 500.
5. Listín vacío: pestaña *Completo* solo con cabecera.

### Task 1: Generar el fichero

**Files:** Create `app/listin_excel_salida.py`, `tests/test_listin_excel_salida.py`; Modify `app/listin_excel.py`

- [x] Tests de estructura, orden, protección, formatos e ida y vuelta; comprobar que fallan
- [x] `generar_excel(contactos: Iterable[Contacto]) -> bytes`
- [x] `leer_excel`: no convertir en vacío textos como `N/A` (`keep_default_na=False`)

### Task 2: Ruta y botón

**Files:** Modify `app/rutas_gestion.py`, `app/templates/index.html`, `app/static/listin_admin.js`, `app/static/listin_admin.css`

- [x] Tests de 401, cabeceras e ida y vuelta por la API; comprobar que fallan
- [x] `GET /api/listin/excel/descargar`
- [x] Botón y pasos en la pestaña; ante un 401 pide la contraseña y reintenta
- [x] Todos los tests y prueba en la aplicación real con una base de datos temporal
