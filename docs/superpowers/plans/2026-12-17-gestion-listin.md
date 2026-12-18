# Gestión del listín desde `/listin`: plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Añadir a `/listin` un botón «Actualizar contactos», protegido por contraseña, que permita dar de alta, editar y cargar contactos desde Excel, con detección de homónimos y repetidos.

**Architecture:** La lógica vive en módulos Python sin dependencia de la web: normalización y comparación, lectura del Excel y servicio de gestión sobre SQLAlchemy. Encima van un router de autenticación (sesión en cookie firmada) y un router JSON `/api/...`. La interfaz es una ventana emergente en `index.html`, controlada por un único fichero JS sin dependencias.

**Tech Stack:** Python 3.11, FastAPI 0.119, SQLAlchemy 2.0, PostgreSQL (producción) / SQLite (tests), pandas + openpyxl, Starlette `SessionMiddleware` (`itsdangerous`), `python-multipart`, pytest + httpx.

**Spec:** `docs/superpowers/specs/2026-12-17-gestion-listin-design.md`

## Global Constraints

- **El usuario hace todos los commits y pushes.** No ejecutar `git commit` ni `git push`. Al final de cada tarea, dejar los cambios en el árbol de trabajo y listar los ficheros tocados.
- Python del entorno: `D:/ProgramFiles/anaconda3/envs/intranet/python.exe` (abreviado `PY` abajo). Tests: `PY -m pytest`.
- Interfaz y mensajes en español. Textos exactos:
  - «Contacto añadido correctamente»
  - «Contacto editado correctamente»
  - «X contactos cargados correctamente», con X = añadidos + actualizados
  - «El contacto está repetido»
  - «Ya existe un contacto con ese nombre y apellidos, ¿Desea continuar?»
  - Botones: «Actualizar contactos», «Sí», «Examinar contacto», «Continuar», «Descartar»
- Sin CDNs ni librerías de frontend externas.
- No modificar `app/importar_listin_v2.py`. La lógica de limpieza se copia, no se importa de él.
- No hay borrado de contactos en ninguna ruta nueva.
- Sesión de administración: 8 horas desde el login (no deslizante).
- Si faltan `ADMIN_PASSWORD` o `SECRET_KEY`, la app no arranca (`RuntimeError` con el nombre de la variable).
- Excel: máximo 5 MB, solo `.xlsx`.
- Longitudes de columna (de `app/models.py`): nombre 100, apellidos 150, tipo_personal 50, sede 100, despacho 50, departamento 150, cargo 150, extension 50, telefono 30.
- Fin de línea: los `.py` existentes usan CRLF. Mantenerlo al editarlos.

## Review Focus

1. **Cabeceras del Excel con espacios o en otra capitalización** (`" Nombre "`, `"TELÉFONO"`): deben aceptarse. Si falta de verdad una columna, el error nombra cuáles faltan. Test en la tarea 2.
2. **La base de datos cambia entre analizar y confirmar** (alguien añade a mano el mismo contacto): la confirmación omite esa fila sin fallar ni duplicar. Test en la tarea 3.
3. **Extensiones/teléfonos que Excel convierte en número** (`1234.0`) o con espacios (`"954 00 00 00"`): se guardan como `1234` y `954 00 00 00`. Test en la tarea 2.
4. **Sesión caducada a mitad de trabajo** (más de 8 h): las rutas responden 401 y la interfaz vuelve a pedir la contraseña sin perder el formulario. Test de 401 en la tarea 4; comportamiento de la interfaz en la lista de la tarea 7.
5. **Fichero que no es un Excel válido** (un `.csv` renombrado, un PDF) o un Excel solo con cabeceras: 400 con «No se pudo leer el fichero Excel» en el primer caso, y análisis con todo a cero en el segundo. Tests en las tareas 2 y 5.

---

## Estructura de ficheros

| Fichero | Acción | Responsabilidad |
|---|---|---|
| `app/normalizacion.py` | Crear | Campos, limpieza de valores, normalización y claves de comparación |
| `app/listin_excel.py` | Crear | Leer y limpiar un `.xlsx` en memoria |
| `app/gestion.py` | Crear | Crear, editar, comprobar, analizar Excel y aplicar carga (SQLAlchemy) |
| `app/auth.py` | Crear | Configuración de admin, login/logout/estado, dependencia `require_admin` |
| `app/rutas_gestion.py` | Crear | Router JSON `/api/contactos/...` y `/api/listin/excel/...` |
| `app/schemas.py` | Modificar | Longitudes máximas, `ContactoFormulario`, modelos de análisis/carga |
| `app/database.py` | Modificar | Permitir `DATABASE_URL` en el entorno (tests) |
| `app/main.py` | Modificar | Middleware de sesión, routers, proteger `POST /contactos/`, quitar rutas de depuración |
| `app/templates/index.html` | Modificar | Botón y estructura de la ventana |
| `app/static/listin_admin.js` | Crear | Toda la lógica de la ventana |
| `app/static/listin_admin.css` | Crear | Estilos de ventana, pestañas, diálogos y mensajes |
| `requirements.txt` | Modificar | `python-multipart`, `itsdangerous` |
| `requirements-dev.txt` | Crear | `-r requirements.txt`, `pytest`, `httpx` |
| `.env.example` | Modificar | `ADMIN_PASSWORD`, `SECRET_KEY` |
| `pytest.ini` | Crear | `testpaths = tests` |
| `tests/conftest.py` | Crear | Entorno de test (SQLite), clientes, limpieza de tabla |
| `tests/test_*.py` | Crear | Uno por módulo |

---

### Task 1: Normalización y comparación (+ puesta en marcha de pytest)

**Files:**
- Create: `app/normalizacion.py`, `requirements-dev.txt`, `pytest.ini`, `tests/__init__.py` (vacío), `tests/test_normalizacion.py`

**Interfaces:**
- Produces:
  - `CAMPOS: tuple[str, ...]`, los nueve campos en el orden del modelo (`nombre`, `apellidos`, `tipo_personal`, `sede`, `despacho`, `departamento`, `cargo`, `extension`, `telefono`)
  - `CAMPOS_OBLIGATORIOS = ("nombre", "apellidos", "tipo_personal")`
  - `limpiar(datos: Mapping[str, Any]) -> dict[str, str | None]`: devuelve los nueve campos. `strip()` en extremos; en los campos opcionales, vacío → `None`; en los obligatorios, vacío → `""`. No cambia mayúsculas ni acentos.
  - `normalizar(valor: str | None) -> str`: `None` → `""`; strip, espacios internos colapsados, `casefold()`, sin diacríticos (NFKD + quitar `combining`).
  - `clave_nombre(datos) -> tuple[str, str]`, `clave_completa(datos) -> tuple[str, ...]`: normalizados.
  - `campos_distintos(a, b) -> list[str]`: campos de `CAMPOS` cuyo valor normalizado difiere, en orden. `a` y `b` pueden ser dicts u objetos `Contacto` (usar un helper `_valor(obj, campo)` que lea con `getattr` o `[]`).

- [ ] **Step 1: Preparar pytest.** `requirements-dev.txt` con `-r requirements.txt`, `pytest==8.4.2`, `httpx==0.28.1`. `pytest.ini` con `[pytest]` y `testpaths = tests`. Instalar: `PY -m pip install -r requirements-dev.txt` (esto instala también lo nuevo de la tarea 4; no importa).

- [ ] **Step 2: Escribir los tests que fallan** en `tests/test_normalizacion.py`:

```python
from app.normalizacion import CAMPOS, limpiar, normalizar, clave_nombre, clave_completa, campos_distintos

def test_normalizar_ignora_mayusculas_acentos_y_espacios():
    assert normalizar("  José   María ") == normalizar("jose maria") == "jose maria"

def test_normalizar_none_y_vacio_son_iguales():
    assert normalizar(None) == normalizar("") == normalizar("   ") == ""

def test_normalizar_conserva_la_enye_como_n():
    assert normalizar("Núñez") == "nunez"

def test_limpiar_opcionales_vacios_a_none_y_conserva_texto():
    d = limpiar({"nombre": " José ", "apellidos": "Pérez", "tipo_personal": "PDI", "despacho": "  ", "telefono": ""})
    assert d["nombre"] == "José"
    assert d["despacho"] is None and d["telefono"] is None and d["sede"] is None
    assert set(d) == set(CAMPOS)

def test_claves():
    a = {"nombre": "José", "apellidos": "García", "tipo_personal": "PDI", "sede": "Madrid"}
    b = {"nombre": "jose ", "apellidos": "GARCIA", "tipo_personal": "pdi", "sede": "madrid", "despacho": ""}
    assert clave_nombre(a) == clave_nombre(b)
    assert clave_completa(a) == clave_completa(b)
    assert campos_distintos(a, {**b, "despacho": "B2"}) == ["despacho"]
```

- [ ] **Step 3: Ejecutar** `PY -m pytest tests/test_normalizacion.py -v`. Esperado: error de importación (`No module named 'app.normalizacion'`).
- [ ] **Step 4: Implementar** `app/normalizacion.py` con las firmas de arriba (solo librería estándar: `unicodedata`, `re`).
- [ ] **Step 5: Ejecutar** el mismo comando. Esperado: 5 passed.

---

### Task 2: Lectura del Excel

**Files:**
- Create: `app/listin_excel.py`, `tests/test_listin_excel.py`

**Interfaces:**
- Consumes: `limpiar`, `CAMPOS` (tarea 1); longitudes de `models.Contacto.__table__.columns[c].type.length`.
- Produces:
  - `class ErrorExcel(Exception)` con el mensaje para el usuario.
  - `@dataclass FilaExcel: fila: int; datos: dict[str, str | None]`, donde `fila` es el número de fila de Excel (cabecera = 1, primera fila de datos = 2).
  - `@dataclass Ignorada: fila: int; motivo: str`
  - `@dataclass Lectura: filas: list[FilaExcel]; ignoradas: list[Ignorada]`
  - `leer_excel(contenido: bytes) -> Lectura`
  - `COLUMNAS_EXCEL: dict[str, str]`: cabecera de Excel → campo (`"Nombre"→"nombre"`, … `"Extensión"→"extension"`, `"Teléfono"→"telefono"`, `"Tipo"→"tipo_personal"`).

Reglas:
- `pd.read_excel(BytesIO(contenido), dtype=str)`. Cualquier excepción → `ErrorExcel("No se pudo leer el fichero Excel")`.
- Cabeceras emparejadas con `normalizar()`, de modo que `" TELÉFONO "` vale por `Teléfono`. Si faltan, `ErrorExcel("Faltan columnas en el Excel: Cargo, Teléfono")` en el orden de `COLUMNAS_EXCEL`.
- Se descartan en silencio las filas totalmente vacías.
- En `extension`/`telefono`, si el valor es dígitos + `".0"`, se quita `".0"`. `"nan"`/`"None"` cuentan como vacío.
- Fila sin nombre o sin apellidos → `Ignorada(fila, "Falta el nombre o los apellidos")`.
- Campo más largo que su columna → `Ignorada(fila, "El campo «despacho» supera 50 caracteres")`, nombrando el primero que falle.
- El tipo se acepta tal cual, incluso vacío → `""`.

- [ ] **Step 1: Escribir los tests que fallan.** Un helper `xlsx(filas: list[dict]) -> bytes` construye el Excel con `pd.DataFrame(...).to_excel(BytesIO, index=False)`.

```python
def test_lee_y_limpia_filas(): ...
    # fila {"Nombre":" Ana ","Apellidos":"Ruiz","Tipo":"PAS","Sede":"Madrid","Despacho":"","Departamento":"X","Cargo":"","Extensión":"1234.0","Teléfono":"954 00 00 00"}
    # assert lectura.filas[0].fila == 2
    # assert lectura.filas[0].datos == {"nombre":"Ana","apellidos":"Ruiz","tipo_personal":"PAS","sede":"Madrid","despacho":None,
    #     "departamento":"X","cargo":None,"extension":"1234","telefono":"954 00 00 00"}

def test_cabeceras_con_espacios_y_mayusculas_se_aceptan(): ...  # cabeceras " NOMBRE ", "apellidos", "TIPO", ...; 1 fila leída

def test_faltan_columnas():
    with pytest.raises(ErrorExcel, match="Faltan columnas en el Excel: Cargo, Teléfono"): ...

def test_fichero_no_excel():
    with pytest.raises(ErrorExcel, match="No se pudo leer el fichero Excel"):
        leer_excel(b"Nombre;Apellidos\nAna;Ruiz")

def test_solo_cabeceras_devuelve_vacio(): ...  # filas == [] e ignoradas == []

def test_fila_sin_apellidos_ignorada_con_numero_de_fila(): ...  # segunda fila de datos → Ignorada(3, "Falta el nombre o los apellidos")

def test_campo_demasiado_largo_ignorado(): ...  # Despacho = "x"*51 → motivo "El campo «despacho» supera 50 caracteres"
```

Escribir los cuerpos completos con los valores indicados en los comentarios.

- [ ] **Step 2: Ejecutar** `PY -m pytest tests/test_listin_excel.py -v`. Esperado: error de importación.
- [ ] **Step 3: Implementar** `app/listin_excel.py`.
- [ ] **Step 4: Ejecutar.** Esperado: 7 passed.

---

### Task 3: Servicio de gestión sobre la base de datos

**Files:**
- Modify: `app/database.py`, `app/schemas.py`
- Create: `app/gestion.py`, `tests/conftest.py`, `tests/test_gestion.py`

**Interfaces:**
- Consumes: tareas 1 y 2.
- Produces in `app/database.py`: si existe la variable de entorno `DATABASE_URL`, se usa tal cual; si no, se construye como ahora. Para SQLite pasar `connect_args={"check_same_thread": False}`.
- Produces in `app/schemas.py`:
  - `ContactoBase`: añadir `Field(max_length=...)` con las longitudes de Global Constraints y `min_length=1` en nombre y apellidos (tras `str_strip_whitespace=True` en `model_config`).
  - `ContactoCreate` sigue igual que ahora: tipo libre.
  - `ContactoFormulario(ContactoCreate)` con `tipo_personal: Literal["PDI", "PAS"]`.
  - `class Contacto` sigue como está.
- Produces in `app/gestion.py`:
  - `class Repetido(Exception)` con el atributo `contacto: models.Contacto` (el existente idéntico).
  - `class NoEncontrado(Exception)`
  - `mismo_nombre(db, datos, excluir_id: int | None = None) -> list[models.Contacto]`, ordenado por id
  - `identico(db, datos, excluir_id: int | None = None) -> models.Contacto | None`
  - `crear(db, datos) -> models.Contacto`: `limpiar` + comprobar `identico` (lanza `Repetido`) + insertar
  - `editar(db, contacto_id: int, datos) -> tuple[models.Contacto, bool]`: `NoEncontrado`; `Repetido` si es idéntico a otro; `False` (sin escribir) si los valores limpios son exactamente los actuales
  - `analizar_excel(db, filas: list[FilaExcel]) -> dict` con claves `nuevos: list[dict]`, `omitidos: int`, `conflictos: list[dict]`. Cada conflicto es `{"fila": int, "excel": dict, "existentes": list[Contacto], "sugerido_id": int}`.
  - `aplicar_carga(db, nuevos: list[dict], decisiones: list[dict]) -> int`. Cada decisión es `{"accion": "actualizar"|"anadir"|"descartar", "datos": dict, "id_destino": int | None}`.

La comparación se hace en Python sobre todos los contactos (`db.query(Contacto).all()`). El listín tiene del orden de cientos de filas.

Algoritmo de `analizar_excel` (no lo determinan las firmas):
```
existentes = todos; por_nombre = clave_nombre → [contactos]; completas = {clave_completa(c)}
vistas = set()
para cada fila:
    k = clave_completa(fila.datos)
    si k en vistas: omitidos += 1; continuar      # repetida dentro del Excel
    vistas.add(k)
    si k en completas: omitidos += 1
    si no, si clave_nombre en por_nombre: conflicto; sugerido = el existente con menos campos_distintos (empate → menor id)
    si no: nuevos.append(fila.datos)
```

Algoritmo de `aplicar_carga`. Usa una sola transacción: ante cualquier excepción, `rollback` y relanzar.
```
ids_por_clave = clave_completa → set(ids) de todos los contactos actuales
para cada dato en nuevos + [d.datos de decisiones con accion == "anadir"]:
    si su clave está en ids_por_clave: omitir; si no: insertar (flush para tener id), registrar clave, contar
para cada decisión "actualizar":
    c = get(id_destino); si no existe: omitir
    si la nueva clave tiene ids distintos de c.id: omitir      # quedaría repetido
    si los valores limpios son iguales a los actuales: omitir
    quitar c.id de la clave antigua, asignar valores, registrar la clave nueva, contar
commit; devolver contador
```

`tests/conftest.py`, antes de importar `app`:
- `os.environ.setdefault` para `DATABASE_URL=sqlite:///<tmp>/test.db`, `ADMIN_PASSWORD=clave-test` y `SECRET_KEY=secreto-test`. Usar `tempfile.mkdtemp()` a nivel de módulo.
- Fixture `db` que hace `Base.metadata.create_all`, borra todas las filas antes de cada test y entrega una `SessionLocal()`.
- Helper `contacto(**kw) -> dict` con valores por defecto `nombre="Ana"`, `apellidos="Ruiz"`, `tipo_personal="PAS"`, `sede="Madrid"`, `despacho="A1"`.

- [ ] **Step 1: Escribir los tests que fallan** en `tests/test_gestion.py`:
  - `test_crear_y_repetido_ignora_mayusculas_y_acentos`: `crear(contacto())` y después `crear(contacto(nombre="ANA ", sede="madrid"))` lanza `Repetido`.
  - `test_homonimo_con_otro_despacho_se_crea`: `crear(contacto(despacho="B2"))` tras el primero funciona, y `len(mismo_nombre(db, contacto())) == 2`.
  - `test_editar_sin_cambios_devuelve_false` y `test_editar_a_identico_de_otro_lanza_repetido`.
  - `test_editar_inexistente_lanza_no_encontrado`.
  - `test_analizar_clasifica`: en la BD, Ana Ruiz A1. En el Excel: (a) idéntica, (b) Ana Ruiz con despacho B2, (c) Luis Gil, (d) igual que (c). Resultado: `omitidos == 2`, `len(conflictos) == 1` con el `sugerido_id` de Ana, y `nuevos == [datos de Luis]`.
  - `test_aplicar_carga_cuenta_anadidos_y_actualizados`: 1 nuevo + actualizar Ana → B2. Devuelve 2 y Ana queda con despacho B2.
  - `test_aplicar_carga_omite_lo_que_aparecio_entre_analizar_y_confirmar` (Review Focus 2): se analiza, después se hace `crear()` del mismo contacto nuevo y luego `aplicar_carga`. Devuelve 0 y en la BD hay un solo registro de ese contacto.
  - `test_aplicar_carga_actualizar_que_dejaria_repetido_se_omite`.
  - `test_aplicar_carga_es_atomica`: una decisión con `datos` que provoca error en la BD (p. ej. `nombre=None` saltándose el esquema) hace que no se guarde ninguna fila y se propague la excepción.
- [ ] **Step 2: Ejecutar** `PY -m pytest tests/test_gestion.py -v`. Esperado: error de importación.
- [ ] **Step 3: Implementar** los cambios en `database.py` y `schemas.py` y el módulo `gestion.py`.
- [ ] **Step 4: Ejecutar** `PY -m pytest -v`. Esperado: pasan todos los tests (tareas 1 a 3).

---

### Task 4: Autenticación, configuración y limpieza de `main.py`

**Files:**
- Create: `app/auth.py`, `tests/test_auth.py`
- Modify: `app/main.py`, `requirements.txt`, `.env.example`

**Interfaces:**
- Produces in `app/auth.py`:
  - `cargar_config() -> tuple[str, str]`: devuelve `(ADMIN_PASSWORD, SECRET_KEY)` del entorno (tras `load_dotenv()`). Si falta o está vacía alguna, `RuntimeError("Falta la variable ADMIN_PASSWORD en el fichero .env")` (o `SECRET_KEY`).
  - `DURACION_SESION = 8 * 3600`
  - `es_admin(request) -> bool`: `request.session.get("admin_desde")` existe y `time.time() - admin_desde < DURACION_SESION`.
  - `require_admin(request)`: dependencia que lanza `HTTPException(401, "Sesión de administración no válida o caducada")`.
  - `router = APIRouter(prefix="/api/admin")` con:
    - `POST /login` (`{"password": str}`): con `secrets.compare_digest`, guarda `admin_desde = time.time()` y devuelve `{"admin": true}`. Si falla, 401 `"Contraseña incorrecta"`.
    - `POST /logout`: `session.clear()`, devuelve `{"admin": false}`.
    - `GET /estado`: devuelve `{"admin": bool}`.
- Modify `app/main.py`:
  - `ADMIN_PASSWORD, SECRET_KEY = auth.cargar_config()` al principio.
  - `app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY, max_age=auth.DURACION_SESION, same_site="lax", https_only=False)`.
  - `app.include_router(auth.router)`.
  - `POST /contactos/`: añadir `Depends(auth.require_admin)`, usar `gestion.crear` y devolver 409 `"El contacto está repetido"` ante `Repetido`.
  - Eliminar las rutas `/debug-connection`, `/test-db`, `/check-tables` y `/check-model`.
- `requirements.txt`: añadir `python-multipart==0.0.20` e `itsdangerous==2.2.0` en el bloque `# Web`.
- `.env.example`: añadir `ADMIN_PASSWORD='cambia_esto'` y `SECRET_KEY='genera una con: python -c "import secrets; print(secrets.token_hex(32))"'`, con un comentario. Añadir las dos variables también al `.env` local del usuario, con valores generados, y avisarle.

`tests/conftest.py` (ampliar): fixtures `client` (`TestClient(app)`) y `admin` (cliente que ya ha hecho login con `clave-test`).

- [ ] **Step 1: Escribir los tests que fallan** en `tests/test_auth.py`:
  - `test_login_correcto_e_incorrecto`: con `"mala"` devuelve 401 y `estado` da `admin` false; con `"clave-test"` devuelve 200 y `estado` da true.
  - `test_logout`.
  - `test_sesion_caduca_a_las_8_horas` (Review Focus 4): tras el login, `monkeypatch.setattr(auth.time, "time", lambda: real + 8*3600 + 1)`. `estado` da `admin` false y `POST /contactos/` devuelve 401.
  - `test_post_contactos_requiere_admin`: sin sesión, 401; con sesión, 200; la segunda vez, el mismo contacto da 409 con `detail == "El contacto está repetido"`.
  - `test_rutas_de_depuracion_eliminadas`: las 4 rutas devuelven 404.
  - `test_cargar_config_sin_password`: con `monkeypatch.delenv("ADMIN_PASSWORD")` lanza `RuntimeError` con `"ADMIN_PASSWORD"` en el mensaje.
- [ ] **Step 2: Ejecutar** `PY -m pytest tests/test_auth.py -v`. Esperado: FAIL.
- [ ] **Step 3: Implementar.**
- [ ] **Step 4: Ejecutar** `PY -m pytest -v`. Esperado: pasan todos.

---

### Task 5: Rutas JSON de gestión

**Files:**
- Create: `app/rutas_gestion.py`, `tests/test_api_gestion.py`
- Modify: `app/schemas.py`, `app/main.py` (`include_router`)

**Interfaces:**
- Consumes: `gestion.*` (tarea 3), `listin_excel.*` (tarea 2), `auth.require_admin` (tarea 4).
- Produces: `router = APIRouter(prefix="/api", dependencies=[Depends(auth.require_admin)])`. Esquemas nuevos en `schemas.py`: `Comprobacion`, `ResultadoEdicion`, `Conflicto`, `AnalisisExcel`, `Decision` y `Carga`, con los campos que se indican abajo.

| Método y ruta | Entrada | Salida |
|---|---|---|
| `GET /api/contactos/buscar?q=` | `q` ≥ 1 carácter | `list[Contacto]`, como mucho 50, ordenados por apellidos y nombre. Busca en nombre, apellidos, nombre completo y departamento, como `/listin` |
| `POST /api/contactos/comprobar?excluir_id=` | `ContactoCreate` | `Comprobacion{mismo_nombre: list[Contacto], repetido: Contacto \| None}` |
| `POST /api/contactos` | `ContactoFormulario` | 201 `Contacto` · 409 `"El contacto está repetido"` |
| `PUT /api/contactos/{id}` | `ContactoFormulario` | 200 `ResultadoEdicion{contacto: Contacto, cambiado: bool}` · 404 `"Contacto no encontrado"` · 409 |
| `POST /api/listin/excel/analizar` | multipart `fichero` | `AnalisisExcel{nuevos: list[ContactoCreate], omitidos: int, ignoradas: list[{fila, motivo}], conflictos: list[Conflicto{fila, excel: ContactoCreate, existentes: list[Contacto], sugerido_id, campos_distintos: dict[int, list[str]]}]}` (clave = id del existente) · 400 con el mensaje de `ErrorExcel` · 400 `"El fichero debe ser un Excel (.xlsx)"` si no acaba en `.xlsx` · 413 `"El fichero supera 5 MB"` |
| `POST /api/listin/excel/confirmar` | `Carga{nuevos: list[ContactoCreate], decisiones: list[Decision{accion: Literal["actualizar","anadir","descartar"], datos: ContactoCreate, id_destino: int \| None}]}` | `{"cargados": int}` · 422 si `actualizar` llega sin `id_destino` (validador del modelo) |

El tamaño se comprueba leyendo `await fichero.read()` y comparando `len` con `5 * 1024 * 1024`.

- [ ] **Step 1: Escribir los tests que fallan** en `tests/test_api_gestion.py`. Todos usan el fixture `admin` salvo el primero.
  - `test_todas_las_rutas_requieren_admin`: con `client` sin sesión, cada ruta devuelve 401.
  - `test_comprobar_mismo_nombre_y_repetido`: con Ana A1 en la BD, comprobar `Ana Ruiz B2` devuelve `mismo_nombre` de longitud 1 y `repetido` None; comprobar `ana ruiz A1` devuelve `repetido` con el id de Ana.
  - `test_comprobar_excluye_el_propio_al_editar`.
  - `test_crear_formulario_exige_pdi_o_pas`: con `tipo_personal="Otro"` devuelve 422.
  - `test_crear_y_editar`: 201; después `PUT` con despacho B2 devuelve `cambiado` true; el mismo `PUT` otra vez da `cambiado` false; `PUT /api/contactos/9999` devuelve 404.
  - `test_buscar_por_nombre_completo_y_departamento`.
  - `test_excel_flujo_completo`: analizar (1 nuevo, 1 omitido, 1 conflicto con `campos_distintos == {id_ana: ["despacho"]}`), después confirmar con `actualizar` y el nuevo: `{"cargados": 2}`.
  - `test_excel_no_xlsx_400` (Review Focus 5): `fichero=("a.csv", b"x")` devuelve 400 `"El fichero debe ser un Excel (.xlsx)"`. Con `("a.xlsx", b"%PDF-1.4")` devuelve 400 `"No se pudo leer el fichero Excel"`.
  - `test_excel_solo_cabeceras`: 200 con todo a cero y listas vacías.
  - `test_excel_mayor_de_5mb_413`.
  - `test_confirmar_actualizar_sin_destino_422`.
- [ ] **Step 2: Ejecutar** `PY -m pytest tests/test_api_gestion.py -v`. Esperado: FAIL (404 en las rutas).
- [ ] **Step 3: Implementar** los esquemas, `app/rutas_gestion.py` y `app.include_router(rutas_gestion.router)` en `main.py`.
- [ ] **Step 4: Ejecutar** `PY -m pytest -v`. Esperado: pasan todos.

---

### Task 6: Interfaz en `/listin`

**Files:**
- Modify: `app/templates/index.html`
- Create: `app/static/listin_admin.js`, `app/static/listin_admin.css`

**Interfaces:**
- Consumes: rutas de las tareas 4 y 5; `sedes` (ya llega a la plantilla).

Estructura (en `index.html`, tras los filtros y antes de la tabla):
- Botón `#btn-actualizar` «Actualizar contactos», junto a «Limpiar filtros» y con el mismo estilo.
- `<datalist id="lista-sedes">` con las `sedes`.
- `#mensaje`: banda de aviso para éxitos y errores. Tras recargar la página, muestra el mensaje guardado en `sessionStorage["mensaje_listin"]` y lo borra.
- `<dialog id="dlg-login">`: contraseña, «Entrar» y «Cancelar»; error en línea si la respuesta es 401.
- `<dialog id="dlg-gestion">`: pestañas «Nuevo contacto», «Cargar Excel» y «Editar contacto», el enlace «Cerrar sesión de administración» y «Cerrar».
  - Un único `<form id="form-contacto">` para el alta y la edición. Tiene los nueve campos con `maxlength` según Global Constraints. `required` en nombre y apellidos. Tipo: `<select>` PDI/PAS. Sede: `list="lista-sedes"`.
  - Pestaña Editar: `#buscar-edicion` y la lista de resultados con el texto «Nombre Apellidos · Sede · Despacho». Al elegir uno se rellena `form-contacto` en modo edición, guardando el `id`.
  - Pestaña Excel: `<input type="file" accept=".xlsx">`, «Analizar», el resumen «N nuevos · M ya estaban en el listín · K con cambios · I filas ignoradas», la lista de ignoradas («Fila 7: motivo»), la tabla de conflictos y «Confirmar carga».
- `<dialog id="dlg-aviso">`: es reutilizable. Recibe el texto, una zona de detalle y los botones que le pase el JS.

Comportamiento (`listin_admin.js`, con un helper `api(metodo, url, cuerpo)` que ante un 401 abre `dlg-login` y, tras entrar, repite la petición; así no se pierde el formulario):
- `#btn-actualizar`: llama a `GET /api/admin/estado`. Si no hay sesión, abre login; si la hay, abre la gestión.
- **Alta**: al guardar se llama a `comprobar`.
  - Si `mismo_nombre` está vacío, se hace `POST`.
  - Si no, aparece el aviso «Ya existe un contacto con ese nombre y apellidos, ¿Desea continuar?» con [Sí] [Examinar contacto].
  - Sí → si `repetido`, «El contacto está repetido» (el formulario se conserva); si no, `POST`.
  - Examinar → muestra una tabla con los existentes y debajo lo introducido, con [Continuar] (igual que Sí) y [Descartar] (cierra el aviso y limpia el formulario).
  - Éxito → `sessionStorage` = «Contacto añadido correctamente» y se recarga.
- **Edición**: se llama a `comprobar?excluir_id=` sin aviso de mismo nombre. Si `repetido`, «El contacto está repetido». Si no, `PUT`. Con `cambiado` false, «No hay cambios que guardar» en `#mensaje` sin recargar. Con true, «Contacto editado correctamente» y se recarga.
- **Excel**: Analizar → resumen y tabla. Cada conflicto muestra una fila por existente (actual) y la fila del Excel, con los campos de `campos_distintos` resaltados (clase `.cambio`). Tiene radio buttons Actualizar (marcado), Añadir como nuevo y Descartar. Si hay más de un existente, un `<select>` elige el destino (por defecto, `sugerido_id`). Confirmar → `{"cargados": X}` → «X contactos cargados correctamente» y se recarga. Si el análisis da 400 o 413, se muestra `detail` en la pestaña.
- La recarga es `location.reload()`, que conserva los filtros de la URL.
- Todo el texto que viene de la base de datos se inserta con `textContent`, nunca con `innerHTML`.

`listin_admin.css`: estilos para `dialog`, `::backdrop`, pestañas, `.cambio` (fondo amarillo suave), `#mensaje.ok` y `#mensaje.error`. Paleta de `sty_ind.css` (azul `#1e5a8e`, texto `#2c3e50`).

- [ ] **Step 1: Implementar** la plantilla, el JS y el CSS.
- [ ] **Step 2: Comprobar** que la plantilla sigue renderizando: `PY -m pytest -v` (pasan todos). Añadir en `tests/test_api_gestion.py` el test `test_listin_muestra_boton`: `GET /listin` devuelve 200 y contiene «Actualizar contactos» y `listin_admin.js`.

---

### Task 7: Verificación contra PostgreSQL real

No hay pruebas automáticas del JavaScript, así que esta tarea es la que valida la interfaz.

- [ ] **Step 1: Montar un PostgreSQL temporal** en el scratchpad (puerto 5499, `initdb -A trust`), `createdb intranet_db` y aplicar `sql/01_estructura.sql`, como en la verificación anterior.
- [ ] **Step 2: Arrancar** con `DB_PORT=5499 PY -m uvicorn app.main:app --port 8765`.
- [ ] **Step 3: Probar las rutas con curl** (login con cookie jar, alta, homónimo, repetido, edición y carga de un Excel generado con acentos). Comprobar las respuestas y el contenido con `psql`.
- [ ] **Step 4: Lista de comprobación en el navegador.** La recorre el usuario, o Claude si dispone de navegador:
  1. Sin sesión, «Actualizar contactos» pide la contraseña; si es incorrecta, muestra el error.
  2. Alta nueva → «Contacto añadido correctamente» y aparece en la tabla.
  3. Alta con el mismo nombre → aviso. Examinar enseña al existente. Descartar limpia el formulario.
  4. Mismo nombre y todos los campos iguales → Sí → «El contacto está repetido» y el formulario se conserva.
  5. Homónimo con otro despacho → Sí → se guarda.
  6. Editar: buscar, cambiar y guardar → «Contacto editado correctamente». Guardar sin cambios → «No hay cambios que guardar».
  7. Excel con nuevos, idénticos, conflictos y una fila sin apellidos → el resumen cuadra y la tabla resalta los cambios → Confirmar → «X contactos cargados correctamente» con la X correcta.
  8. Borrar la cookie con la ventana abierta y guardar → pide la contraseña y, al entrar, termina el guardado.
  9. Los filtros de la URL se mantienen después de recargar.
- [ ] **Step 5: Parar** uvicorn y PostgreSQL por su PID o con `pg_ctl stop`, y borrar el directorio temporal.
- [ ] **Step 6: Informar** al usuario de los ficheros cambiados, de las variables nuevas del `.env` que debe crear en el servidor (`ADMIN_PASSWORD`, `SECRET_KEY`) y de que el entorno necesita `conda env update -f environment.yml --prune` por las nuevas dependencias.
