import pytest

from app import auth
from tests.conftest import contacto


def test_login_incorrecto(client):
    r = client.post("/api/admin/login", json={"password": "mala"})
    assert r.status_code == 401
    assert r.json()["detail"] == "Contraseña incorrecta"
    assert client.get("/api/admin/estado").json() == {"admin": False}


def test_login_correcto(client):
    r = client.post("/api/admin/login", json={"password": "clave-test"})
    assert r.status_code == 200
    assert client.get("/api/admin/estado").json() == {"admin": True}


def test_logout(admin):
    assert admin.post("/api/admin/logout").json() == {"admin": False}
    assert admin.get("/api/admin/estado").json() == {"admin": False}


def test_sesion_caduca_a_las_8_horas(admin, monkeypatch):
    inicio = auth.ahora()
    monkeypatch.setattr(auth, "ahora", lambda: inicio + 8 * 3600 - 60)
    assert admin.get("/api/admin/estado").json() == {"admin": True}
    monkeypatch.setattr(auth, "ahora", lambda: inicio + 8 * 3600 + 1)
    assert admin.get("/api/admin/estado").json() == {"admin": False}
    r = admin.post("/contactos/", json=contacto())
    assert r.status_code == 401
    assert r.json()["detail"] == "Sesión de administración no válida o caducada"


def test_post_contactos_requiere_admin(client):
    assert client.post("/contactos/", json=contacto()).status_code == 401
    client.post("/api/admin/login", json={"password": "clave-test"})
    assert client.post("/contactos/", json=contacto()).status_code == 200
    r = client.post("/contactos/", json=contacto(nombre="ANA"))
    assert r.status_code == 409
    assert r.json()["detail"] == "El contacto está repetido"


def test_listado_publico_sigue_abierto(client):
    assert client.get("/listin").status_code == 200
    assert client.get("/contactos/").status_code == 200


@pytest.mark.parametrize("ruta", ["/debug-connection", "/test-db", "/check-tables", "/check-model"])
def test_rutas_de_depuracion_eliminadas(client, ruta):
    assert client.get(ruta).status_code == 404


@pytest.mark.parametrize("variable", ["ADMIN_PASSWORD", "SECRET_KEY"])
def test_cargar_config_sin_variable(monkeypatch, variable):
    monkeypatch.setenv(variable, "")
    with pytest.raises(RuntimeError, match=variable):
        auth.cargar_config()


def test_cargar_config_devuelve_valores():
    assert auth.cargar_config() == ("clave-test", "secreto-test")
