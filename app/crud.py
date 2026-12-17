from sqlalchemy.orm import Session
from . import models, schemas


def get_contactos(db: Session, skip: int = 0, limit: int = 100):
    return db.query(models.Contacto).offset(skip).limit(limit).all()


def create_contacto(db: Session, contacto: schemas.ContactoCreate):
    db_contacto = models.Contacto(**contacto.dict())
    db.add(db_contacto)
    db.commit()
    db.refresh(db_contacto)
    return db_contacto
