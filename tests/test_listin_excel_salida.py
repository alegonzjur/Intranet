from datetime import date
from io import BytesIO

import pytest
from openpyxl import load_workbook

from app.listin_excel import leer_excel
from app.listin_excel_salida import generar_excel
from app.models import Contacto
from app.normalizacion import limpiar
from tests.conftest import contacto

COLUMNAS = ["Nombre", "Apellidos", "Tipo", "Sede", "Departamento", "Cargo", "Despacho", "Teléfono", "Extensión"]
RUTA = "/api/listin/excel/descargar"


def libro(*filas):
    return load_workbook(BytesIO(generar_excel([Contacto(**contacto(**f)) for f in filas])))


def nombres(hoja):
    return [f[0] for f in hoja.iter_rows(min_row=2, values_only=True)]


def test_pestanas_columnas_y_orden():
    wb = libro(
        {"nombre": "Zoe", "sede": "Bormujos"},
        {"nombre": "Luis", "sede": "Ciempozuelos"},
        {"nombre": "Ana", "sede": "Bormujos"},
        {"nombre": "Eva", "sede": None},
    )
    assert wb.sheetnames == ["Completo", "Bormujos", "Ciempozuelos"]
    for hoja in wb:
        assert [c.value for c in hoja[1]] == COLUMNAS
    assert nombres(wb["Completo"]) == ["Zoe", "Ana", "Luis", "Eva"]
    assert nombres(wb["Bormujos"]) == ["Zoe", "Ana"]


def test_aspecto_y_proteccion():
    wb = libro({"sede": "Bormujos"})
    completo, sede = wb.worksheets
    assert wb.active is completo
    assert completo.auto_filter.ref == "A1:I2"
    assert not completo.protection.sheet
    assert sede.protection.sheet and sede.protection.password is None
    assert completo["A2"].font.name == "Aptos Narrow"
    assert completo["A1"].border.left.style == "thin"
    assert completo.column_dimensions["F"].width > 50


def test_listin_vacio():
    wb = libro()
    assert wb.sheetnames == ["Completo"]
    assert [c.value for c in wb["Completo"][1]] == COLUMNAS


def test_misma_sede_escrita_distinto_comparte_pestana():
    wb = libro({"sede": "Córdoba"}, {"nombre": "Luis", "sede": "cordoba "})
    assert wb.sheetnames == ["Completo", "Córdoba"]
    assert nombres(wb["Córdoba"]) == ["Ana", "Luis"]


@pytest.mark.parametrize("sede", ["a/b:c*[d]?\\", "x" * 60, "'Madrid'", "completo", "History", "///"])
def test_sedes_no_validas_como_pestana(sede):
    wb = libro({"sede": sede}, {"nombre": "Luis", "sede": sede + " 2"})
    assert len({t.casefold() for t in wb.sheetnames}) == 3
    assert all(0 < len(t) <= 31 for t in wb.sheetnames)
    assert wb.worksheets[0]["D2"].value == sede


def test_numeros_y_textos():
    hoja = libro({"extension": "1234", "telefono": "0123"}, {"extension": "=1+1", "telefono": "+34 954"})["Completo"]
    assert hoja["I2"].value == 1234
    assert hoja["H2"].value == "0123"
    assert (hoja["I3"].value, hoja["I3"].data_type) == ("=1+1", "s")


def test_caracteres_de_control_se_quitan():
    assert libro({"cargo": "Jefa\x0b"})["Completo"]["F2"].value == "Jefa"


def test_ida_y_vuelta_conserva_los_datos():
    datos = [
        contacto(extension="1234", telefono="+34 954 00 00 00", cargo="=1+1"),
        contacto(nombre="Luis", extension="0123", telefono="N/A", sede=None, tipo_personal="Museo"),
    ]
    lectura = leer_excel(generar_excel([Contacto(**d) for d in datos]))
    assert lectura.ignoradas == []
    assert [f.datos for f in lectura.filas] == [limpiar(d) for d in datos]


def test_descargar_requiere_admin(client):
    assert client.get(RUTA).status_code == 401


def test_descargar_y_volver_a_cargar_no_propone_cambios(admin):
    for datos in (contacto(), contacto(sede="Bormujos"), contacto(nombre="Luis", extension="77")):
        assert admin.post("/api/contactos", json=datos).status_code == 201
    r = admin.get(RUTA)
    assert r.status_code == 200
    assert f"listin_{date.today().isoformat()}.xlsx" in r.headers["content-disposition"]
    assert r.headers["cache-control"] == "no-store"
    analisis = admin.post("/api/listin/excel/analizar", files={"fichero": ("l.xlsx", r.content)}).json()
    assert analisis == {"nuevos": [], "omitidos": 3, "conflictos": [], "ignoradas": []}


def test_boton_de_descarga_en_la_pagina(client):
    assert 'id="btn-descargar-excel"' in client.get("/listin").text
