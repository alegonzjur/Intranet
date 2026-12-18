from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ContactoBase(BaseModel):
    nombre: str
    apellidos: str
    tipo_personal: str
    sede: Optional[str] = None
    despacho: Optional[str] = None
    departamento: Optional[str] = None
    cargo: Optional[str] = None
    extension: Optional[str] = None
    telefono: Optional[str] = None


class ContactoCreate(ContactoBase):
    """Datos de entrada: mismas longitudes que las columnas de la tabla."""

    model_config = ConfigDict(str_strip_whitespace=True)

    nombre: str = Field(min_length=1, max_length=100)
    apellidos: str = Field(min_length=1, max_length=150)
    tipo_personal: str = Field(max_length=50)
    sede: Optional[str] = Field(default=None, max_length=100)
    despacho: Optional[str] = Field(default=None, max_length=50)
    departamento: Optional[str] = Field(default=None, max_length=150)
    cargo: Optional[str] = Field(default=None, max_length=150)
    extension: Optional[str] = Field(default=None, max_length=50)
    telefono: Optional[str] = Field(default=None, max_length=30)


class ContactoFormulario(ContactoCreate):
    """Alta y edición desde la ventana de /listin: el tipo solo puede ser PDI o PAS."""

    tipo_personal: Literal["PDI", "PAS"]


class Contacto(ContactoBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    fecha_creacion: Optional[datetime] = None


# ---------------------------------------------------------------------------
# Gestión del listín desde /listin (rutas /api/...)
# ---------------------------------------------------------------------------


class Comprobacion(BaseModel):
    mismo_nombre: list[Contacto]
    repetido: Optional[Contacto] = None


class ResultadoEdicion(BaseModel):
    contacto: Contacto
    cambiado: bool


class FilaIgnorada(BaseModel):
    fila: int
    motivo: str


class Conflicto(BaseModel):
    fila: int
    excel: ContactoCreate
    existentes: list[Contacto]
    sugerido_id: int
    # "anadir" cuando todos los existentes con ese nombre ya están cogidos por
    # otras filas del Excel (homónimo de otro campus)
    accion_sugerida: Literal["actualizar", "anadir"]
    campos_distintos: dict[int, list[str]]  # id del existente -> campos que cambian


class AnalisisExcel(BaseModel):
    nuevos: list[ContactoCreate]
    omitidos: int
    ignoradas: list[FilaIgnorada]
    conflictos: list[Conflicto]


class Decision(BaseModel):
    accion: Literal["actualizar", "anadir", "descartar"]
    datos: ContactoCreate
    id_destino: Optional[int] = None

    @model_validator(mode="after")
    def actualizar_necesita_destino(self):
        if self.accion == "actualizar" and self.id_destino is None:
            raise ValueError("Para actualizar hay que indicar el contacto de destino")
        return self


class Carga(BaseModel):
    nuevos: list[ContactoCreate]
    decisiones: list[Decision]
