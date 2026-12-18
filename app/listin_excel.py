"""Lectura del Excel del listín telefónico.

Mismo formato y limpieza que app/importar_listin_v2.py, pero trabaja en
memoria y no toca la base de datos.
"""

from dataclasses import dataclass
from io import BytesIO

import pandas as pd

from .models import Contacto
from .normalizacion import CAMPOS, limpiar, normalizar

# Cabecera del Excel -> campo de la base de datos
COLUMNAS_EXCEL = {
    "Nombre": "nombre",
    "Apellidos": "apellidos",
    "Tipo": "tipo_personal",
    "Sede": "sede",
    "Despacho": "despacho",
    "Departamento": "departamento",
    "Cargo": "cargo",
    "Extensión": "extension",
    "Teléfono": "telefono",
}

CAMPOS_NUMERICOS = ("extension", "telefono")
LONGITUDES = {campo: Contacto.__table__.columns[campo].type.length for campo in CAMPOS}


class ErrorExcel(Exception):
    """Error con un mensaje apto para mostrar al usuario."""


@dataclass
class FilaExcel:
    fila: int  # Número de fila en Excel (la cabecera es la 1)
    datos: dict[str, str | None]


@dataclass
class Ignorada:
    fila: int
    motivo: str


@dataclass
class Lectura:
    filas: list[FilaExcel]
    ignoradas: list[Ignorada]


def _texto(valor) -> str:
    if valor is None or pd.isna(valor):
        return ""
    texto = str(valor).strip()
    return "" if texto.lower() in ("nan", "none") else texto


def _quitar_punto_cero(texto: str) -> str:
    """Excel guarda los números como 1234.0: se quita el '.0' si el resto son dígitos."""
    if texto.endswith(".0") and texto[:-2].isdigit():
        return texto[:-2]
    return texto


def leer_excel(contenido: bytes) -> Lectura:
    try:
        # keep_default_na=False: textos como "N/A" se conservan, no se toman por vacíos
        df = pd.read_excel(BytesIO(contenido), dtype=str, keep_default_na=False, na_values=[""])
    except Exception as exc:
        raise ErrorExcel("No se pudo leer el fichero Excel") from exc

    # Emparejar cabeceras sin tener en cuenta mayúsculas, acentos ni espacios
    por_normalizada = {normalizar(str(c)): c for c in df.columns}
    renombrar = {}
    faltan = []
    for cabecera, campo in COLUMNAS_EXCEL.items():
        original = por_normalizada.get(normalizar(cabecera))
        if original is None:
            faltan.append(cabecera)
        else:
            renombrar[original] = campo
    if faltan:
        raise ErrorExcel("Faltan columnas en el Excel: " + ", ".join(faltan))

    df = df[list(renombrar)].rename(columns=renombrar)

    filas: list[FilaExcel] = []
    ignoradas: list[Ignorada] = []
    for indice, registro in df.iterrows():
        numero = int(indice) + 2
        valores = {campo: _texto(registro[campo]) for campo in CAMPOS}
        if not any(valores.values()):
            continue
        for campo in CAMPOS_NUMERICOS:
            valores[campo] = _quitar_punto_cero(valores[campo])

        datos = limpiar(valores)
        if not datos["nombre"] or not datos["apellidos"]:
            ignoradas.append(Ignorada(numero, "Falta el nombre o los apellidos"))
            continue
        demasiado_largo = next(
            (c for c in CAMPOS if datos[c] and len(datos[c]) > LONGITUDES[c]), None
        )
        if demasiado_largo:
            ignoradas.append(
                Ignorada(
                    numero,
                    f"El campo «{demasiado_largo}» supera {LONGITUDES[demasiado_largo]} caracteres",
                )
            )
            continue
        filas.append(FilaExcel(numero, datos))

    return Lectura(filas, ignoradas)
