"""Genera el Excel descargable del listín, con la forma del que usa administración.

La pestaña «Completo» lleva todos los contactos y es la única que se vuelve a
cargar. Las pestañas por sede son de consulta: van protegidas (sin contraseña)
para que nadie edite ahí datos que después no se cargarían.
"""

import re
from io import BytesIO
from typing import Iterable

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Border, Font, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from .listin_excel import CAMPOS_NUMERICOS
from .models import Contacto
from .normalizacion import normalizar

HOJA_COMPLETA = "Completo"

# (cabecera, campo, ancho de la columna)
COLUMNAS = (
    ("Nombre", "nombre", 21),
    ("Apellidos", "apellidos", 24),
    ("Tipo", "tipo_personal", 20.5),
    ("Sede", "sede", 19),
    ("Departamento", "departamento", 39.5),
    ("Cargo", "cargo", 55.5),
    ("Despacho", "despacho", 32.5),
    ("Teléfono", "telefono", 22),
    ("Extensión", "extension", 21),
)

_FUENTE = Font(name="Aptos Narrow", size=11)
_LADO = Side(style="thin")
_BORDE = Border(left=_LADO, right=_LADO, top=_LADO, bottom=_LADO)

_NUMERO = re.compile(r"0|[1-9][0-9]{0,14}")  # Excel guarda 15 cifras exactas
_NO_VALIDOS_EN_HOJA = re.compile(r"[\[\]:*?/\\]")
_LARGO_HOJA = 31


def _escribir(hoja: Worksheet, contactos: list[Contacto]) -> None:
    for columna, (cabecera, _, ancho) in enumerate(COLUMNAS, start=1):
        celda = hoja.cell(1, columna, cabecera)
        celda.font = _FUENTE
        celda.border = _BORDE
        hoja.column_dimensions[get_column_letter(columna)].width = ancho

    for fila, contacto in enumerate(contactos, start=2):
        for columna, (_, campo, _) in enumerate(COLUMNAS, start=1):
            celda = hoja.cell(fila, columna)
            celda.font = _FUENTE
            texto = ILLEGAL_CHARACTERS_RE.sub("", getattr(contacto, campo) or "")
            if not texto:
                continue
            if campo in CAMPOS_NUMERICOS and _NUMERO.fullmatch(texto):
                celda.value = int(texto)
            else:
                celda.value = texto
                celda.data_type = "s"  # nunca como fórmula, aunque empiece por "="


def _titulo_hoja(sede: str, usados: set[str]) -> str:
    """Nombre de pestaña válido en Excel y distinto de los ya usados."""
    limpio = _NO_VALIDOS_EN_HOJA.sub(" ", ILLEGAL_CHARACTERS_RE.sub("", sede))
    base = " ".join(limpio.split()).strip("' ") or "Sede"
    titulo = base[:_LARGO_HOJA].rstrip("' ")
    numero = 2
    while titulo.casefold() in usados:
        sufijo = f" ({numero})"
        titulo = base[: _LARGO_HOJA - len(sufijo)] + sufijo
        numero += 1
    usados.add(titulo.casefold())
    return titulo


def generar_excel(contactos: Iterable[Contacto]) -> bytes:
    """Crea el .xlsx. Las sedes salen en el orden en que aparecen en `contactos`."""
    por_sede: dict[str, list[Contacto]] = {}
    for contacto in contactos:
        por_sede.setdefault(normalizar(contacto.sede), []).append(contacto)
    sin_sede = por_sede.pop("", [])

    libro = Workbook()
    completo = libro.active
    completo.title = HOJA_COMPLETA
    todos = [c for grupo in por_sede.values() for c in grupo] + sin_sede
    _escribir(completo, todos)
    completo.auto_filter.ref = f"A1:{get_column_letter(len(COLUMNAS))}{len(todos) + 1}"

    # "History" es un nombre reservado por Excel
    usados = {HOJA_COMPLETA.casefold(), "history"}
    for grupo in por_sede.values():
        hoja = libro.create_sheet(_titulo_hoja(grupo[0].sede, usados))
        _escribir(hoja, grupo)
        hoja.protection.sheet = True
        hoja.protection.formatColumns = False  # permite ensanchar columnas

    salida = BytesIO()
    libro.save(salida)
    return salida.getvalue()
