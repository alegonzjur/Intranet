from pydantic import BaseModel
from datetime import datetime
from typing import Optional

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
    pass

class Contacto(ContactoBase):
    id: int
    fecha_creacion: Optional[datetime] = None

    class Config:
        from_attributes = True