"""Alta, edición, borrado y carga desde Excel de contactos, con detección de duplicados.

Dos niveles de coincidencia (ver docs/superpowers/specs/2026-12-17-gestion-listin-design.md):
- mismo nombre: coinciden nombre y apellidos. Solo se avisa.
- repetido (idéntico): coinciden los nueve campos. Nunca se guarda.

La comparación se hace en Python sobre todos los contactos: el listín tiene
del orden de cientos de filas.
"""

from typing import Any, Iterable

from sqlalchemy.orm import Session

from .listin_excel import FilaExcel
from .models import Contacto
from .normalizacion import CAMPOS, campos_distintos, clave_completa, clave_nombre, limpiar


class Repetido(Exception):
    """Ya existe un contacto con los nueve campos iguales."""

    def __init__(self, contacto: Contacto):
        super().__init__("El contacto está repetido")
        self.contacto = contacto


class NoEncontrado(Exception):
    pass


def _todos(db: Session) -> list[Contacto]:
    return db.query(Contacto).order_by(Contacto.id).all()


def _datos(datos: Any) -> dict:
    """Acepta dicts o modelos de Pydantic."""
    return datos.model_dump() if hasattr(datos, "model_dump") else dict(datos)


def mismo_nombre(db: Session, datos: Any, excluir_id: int | None = None) -> list[Contacto]:
    clave = clave_nombre(_datos(datos))
    return [c for c in _todos(db) if c.id != excluir_id and clave_nombre(c) == clave]


def identico(db: Session, datos: Any, excluir_id: int | None = None) -> Contacto | None:
    clave = clave_completa(_datos(datos))
    return next(
        (c for c in _todos(db) if c.id != excluir_id and clave_completa(c) == clave), None
    )


def _valores_actuales(c: Contacto) -> dict:
    return {campo: getattr(c, campo) for campo in CAMPOS}


def crear(db: Session, datos: Any) -> Contacto:
    limpio = limpiar(_datos(datos))
    existente = identico(db, limpio)
    if existente is not None:
        raise Repetido(existente)
    nuevo = Contacto(**limpio)
    db.add(nuevo)
    db.commit()
    db.refresh(nuevo)
    return nuevo


def editar(db: Session, contacto_id: int, datos: Any) -> tuple[Contacto, bool]:
    """Devuelve (contacto, cambiado). Si no hay cambios no se escribe nada."""
    actual = db.get(Contacto, contacto_id)
    if actual is None:
        raise NoEncontrado(contacto_id)
    limpio = limpiar(_datos(datos))
    existente = identico(db, limpio, excluir_id=contacto_id)
    if existente is not None:
        raise Repetido(existente)
    if limpio == limpiar(_valores_actuales(actual)):
        return actual, False
    for campo, valor in limpio.items():
        setattr(actual, campo, valor)
    db.commit()
    db.refresh(actual)
    return actual, True


def eliminar(db: Session, contacto_id: int) -> None:
    """Borra el contacto definitivamente."""
    borrados = db.query(Contacto).filter(Contacto.id == contacto_id).delete()
    db.commit()
    if not borrados:
        raise NoEncontrado(contacto_id)


def analizar_excel(db: Session, filas: Iterable[FilaExcel]) -> dict:
    """Clasifica las filas del Excel sin guardar nada."""
    existentes = _todos(db)
    por_nombre: dict[tuple, list[Contacto]] = {}
    for c in existentes:
        por_nombre.setdefault(clave_nombre(c), []).append(c)
    por_clave = {clave_completa(c): c for c in existentes}

    nuevos: list[dict] = []
    pendientes: list[FilaExcel] = []
    omitidos = 0
    vistas: set[tuple] = set()
    # Contactos existentes que no deben proponerse para actualizar: los que
    # aparecen tal cual en el Excel y los ya sugeridos para otra fila. Así un
    # homónimo de otro campus no sobrescribe a la persona que ya estaba.
    ocupados: set[int] = set()

    # 1.ª pasada: idénticas, nuevas y posibles conflictos
    for fila in filas:
        clave = clave_completa(fila.datos)
        if clave in vistas:  # repetida dentro del propio Excel
            omitidos += 1
            continue
        vistas.add(clave)

        if clave in por_clave:
            omitidos += 1
            ocupados.add(por_clave[clave].id)
        elif clave_nombre(fila.datos) in por_nombre:
            pendientes.append(fila)
        else:
            nuevos.append(fila.datos)

    # 2.ª pasada: sugerir solo contactos libres; si no queda ninguno, añadir
    conflictos: list[dict] = []
    for fila in pendientes:
        candidatos = por_nombre[clave_nombre(fila.datos)]

        def parecido(c: Contacto) -> tuple:
            return (len(campos_distintos(c, fila.datos)), c.id)

        libres = [c for c in candidatos if c.id not in ocupados]
        if libres:
            sugerido = min(libres, key=parecido)
            ocupados.add(sugerido.id)
            accion = "actualizar"
        else:
            sugerido = min(candidatos, key=parecido)
            accion = "anadir"
        conflictos.append(
            {
                "fila": fila.fila,
                "excel": fila.datos,
                "existentes": candidatos,
                "sugerido_id": sugerido.id,
                "accion_sugerida": accion,
            }
        )

    return {"nuevos": nuevos, "omitidos": omitidos, "conflictos": conflictos}


def aplicar_carga(db: Session, nuevos: list, decisiones: list) -> dict[str, int]:
    """Aplica en una sola transacción las altas y actualizaciones confirmadas.

    Vuelve a comprobar todo contra la base de datos actual: lo que haya pasado
    a estar repetido desde el análisis se omite, y cada contacto existente se
    actualiza como mucho una vez. Devuelve {"cargados": añadidos + actualizados,
    "omitidos": filas confirmadas que no se aplicaron}. Las filas que el usuario
    descartó no cuentan como omitidas.
    """
    decisiones = [_datos(d) for d in decisiones]
    try:
        ids_por_clave: dict[tuple, set[int]] = {}
        for c in _todos(db):
            ids_por_clave.setdefault(clave_completa(c), set()).add(c.id)

        cargados = 0
        omitidos = 0
        actualizados: set[int] = set()
        altas = [limpiar(_datos(d)) for d in nuevos] + [
            limpiar(_datos(d["datos"])) for d in decisiones if d["accion"] == "anadir"
        ]
        for datos in altas:
            clave = clave_completa(datos)
            if ids_por_clave.get(clave):
                omitidos += 1
                continue
            nuevo = Contacto(**datos)
            db.add(nuevo)
            db.flush()
            ids_por_clave.setdefault(clave, set()).add(nuevo.id)
            cargados += 1

        for decision in decisiones:
            if decision["accion"] != "actualizar":
                continue
            actual = db.get(Contacto, decision["id_destino"])
            datos = limpiar(_datos(decision["datos"]))
            clave_nueva = clave_completa(datos)
            if (
                actual is None
                or actual.id in actualizados  # otra fila ya actualizó este contacto
                or ids_por_clave.get(clave_nueva, set()) - {actual.id}  # quedaría repetido
                or datos == limpiar(_valores_actuales(actual))  # sin cambios
            ):
                omitidos += 1
                continue
            ids_por_clave.get(clave_completa(actual), set()).discard(actual.id)
            for campo, valor in datos.items():
                setattr(actual, campo, valor)
            db.flush()
            ids_por_clave.setdefault(clave_nueva, set()).add(actual.id)
            actualizados.add(actual.id)
            cargados += 1

        db.commit()
        return {"cargados": cargados, "omitidos": omitidos}
    except Exception:
        db.rollback()
        raise
