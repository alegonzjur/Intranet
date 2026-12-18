"""Configuración común de los tests.

Las variables se fijan ANTES de importar la aplicación, para que los tests
usen siempre una base de datos SQLite temporal y nunca la real.
"""

import os
import tempfile
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="intranet-tests-"))
os.environ["DATABASE_URL"] = f"sqlite:///{(_TMP / 'test.db').as_posix()}"
os.environ["ADMIN_PASSWORD"] = "clave-test"
os.environ["SECRET_KEY"] = "secreto-test"

import pytest  # noqa: E402

from app import models  # noqa: E402
from app.database import Base, SessionLocal, engine  # noqa: E402


def contacto(**kw):
    datos = {
        "nombre": "Ana",
        "apellidos": "Ruiz",
        "tipo_personal": "PAS",
        "sede": "Madrid",
        "despacho": "A1",
    }
    datos.update(kw)
    return datos


@pytest.fixture
def client(db):
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as cliente:
        yield cliente


@pytest.fixture
def admin(client):
    respuesta = client.post("/api/admin/login", json={"password": "clave-test"})
    assert respuesta.status_code == 200
    return client


@pytest.fixture
def db():
    Base.metadata.create_all(bind=engine)
    sesion = SessionLocal()
    sesion.query(models.Contacto).delete()
    sesion.commit()
    try:
        yield sesion
    finally:
        sesion.close()
