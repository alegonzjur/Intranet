import pytest

from app import gestion, models
from tests.conftest import contacto


def test_eliminar_borra_solo_el_indicado(db):
    ana = gestion.crear(db, contacto())
    homonima = gestion.crear(db, contacto(sede="Bormujos"))
    ana_id, homonima_id = ana.id, homonima.id
    gestion.eliminar(db, ana_id)
    assert [c.id for c in db.query(models.Contacto).all()] == [homonima_id]


def test_eliminar_inexistente(db):
    with pytest.raises(gestion.NoEncontrado):
        gestion.eliminar(db, 999)


def test_api_requiere_admin_y_no_borra(client, db):
    ana = gestion.crear(db, contacto())
    assert client.delete(f"/api/contactos/{ana.id}").status_code == 401
    assert db.query(models.Contacto).count() == 1


def test_api_eliminar_y_repetir(admin):
    ana = admin.post("/api/contactos", json=contacto()).json()
    assert admin.delete(f"/api/contactos/{ana['id']}").status_code == 204
    assert admin.get("/api/contactos/buscar?q=ana").json() == []
    r = admin.delete(f"/api/contactos/{ana['id']}")
    assert r.status_code == 404
    assert r.json()["detail"] == "El contacto ya no existe"


def test_confirmar_excel_omite_actualizar_un_contacto_eliminado(admin):
    ana = admin.post("/api/contactos", json=contacto()).json()
    admin.delete(f"/api/contactos/{ana['id']}")
    decision = {"accion": "actualizar", "datos": contacto(despacho="B2"), "id_destino": ana["id"]}
    r = admin.post("/api/listin/excel/confirmar", json={"nuevos": [], "decisiones": [decision]})
    assert r.json() == {"cargados": 0, "omitidos": 1}


def test_pagina_incluye_pestana_y_lista_de_nuevos(client):
    html = client.get("/listin").text
    assert 'data-pestana="eliminar"' in html
    assert 'id="nuevos-excel"' in html
