"""Limpieza de datos de contactos y comparación para detectar homónimos y repetidos.

- limpiar(): prepara los valores para guardarlos (respeta mayúsculas y acentos).
- normalizar() y las claves: solo para comparar (ignoran mayúsculas, acentos y
  espacios sobrantes; vacío y None son lo mismo).
"""

import re
import unicodedata
from typing import Any, Mapping

CAMPOS = (
    "nombre",
    "apellidos",
    "tipo_personal",
    "sede",
    "despacho",
    "departamento",
    "cargo",
    "extension",
    "telefono",
)
CAMPOS_OBLIGATORIOS = ("nombre", "apellidos", "tipo_personal")

_ESPACIOS = re.compile(r"\s+")


def _valor(obj: Any, campo: str) -> Any:
    """Lee un campo de un dict o de un objeto (p. ej. models.Contacto)."""
    if isinstance(obj, Mapping):
        return obj.get(campo)
    return getattr(obj, campo, None)


def limpiar(datos: Any) -> dict[str, str | None]:
    """Devuelve los nueve campos listos para guardar.

    Quita espacios en los extremos. Los campos opcionales vacíos pasan a None;
    los obligatorios vacíos quedan como cadena vacía.
    """
    limpio: dict[str, str | None] = {}
    for campo in CAMPOS:
        valor = _valor(datos, campo)
        valor = "" if valor is None else str(valor).strip()
        if not valor and campo not in CAMPOS_OBLIGATORIOS:
            limpio[campo] = None
        else:
            limpio[campo] = valor
    return limpio


def normalizar(valor: str | None) -> str:
    """Forma comparable de un valor: sin acentos, en minúsculas y con espacios simples."""
    if valor is None:
        return ""
    texto = _ESPACIOS.sub(" ", str(valor)).strip().casefold()
    descompuesto = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in descompuesto if not unicodedata.combining(c))


def clave_nombre(datos: Any) -> tuple[str, str]:
    return (normalizar(_valor(datos, "nombre")), normalizar(_valor(datos, "apellidos")))


def clave_completa(datos: Any) -> tuple[str, ...]:
    return tuple(normalizar(_valor(datos, campo)) for campo in CAMPOS)


def campos_distintos(a: Any, b: Any) -> list[str]:
    """Campos cuyo valor normalizado difiere entre a y b, en el orden de CAMPOS."""
    return [
        campo
        for campo in CAMPOS
        if normalizar(_valor(a, campo)) != normalizar(_valor(b, campo))
    ]


def coincide_busqueda(contacto: Any, texto: str) -> bool:
    """True si el texto aparece en el nombre, los apellidos, el nombre completo o el
    departamento, sin tener en cuenta mayúsculas, acentos ni espacios sobrantes."""
    buscado = normalizar(texto)
    nombre = normalizar(_valor(contacto, "nombre"))
    apellidos = normalizar(_valor(contacto, "apellidos"))
    candidatos = (nombre, apellidos, f"{nombre} {apellidos}", normalizar(_valor(contacto, "departamento")))
    return any(buscado in candidato for candidato in candidatos)
