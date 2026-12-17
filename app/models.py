from sqlalchemy import Column, Integer, String, TIMESTAMP, func
from .database import Base

class Contacto(Base):
    __tablename__ = "listin_telefonico"

    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String(100), nullable=False)
    apellidos = Column(String(150), nullable=False)
    tipo_personal = Column(String(50), nullable=False)
    sede = Column(String(100))
    despacho = Column(String(50))
    departamento = Column(String(150))
    cargo = Column(String(150))
    extension = Column(String(50))
    telefono = Column(String(30))
    fecha_creacion = Column(TIMESTAMP, server_default=func.current_timestamp())