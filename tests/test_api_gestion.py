from io import BytesIO

import pandas as pd
import pytest

from tests.conftest import contacto

CABECERAS = ["Nombre", "Apellidos", "Tipo", "Sede", "Despacho", "Departamento", "Cargo", "Extensión", "Teléfono"]


def fila_excel(**kw):
    datos = contacto(**kw)
    return [
        datos.get(c, "")
        for c in ["nombre", "apellidos", "tipo_personal", "sede", "despacho", "departamento", "cargo", "extension", "telefono"]
    ]


def xlsx(filas):
    buf = BytesIO()
    pd.DataFrame(filas, columns=CABECERAS).to_excel(buf, index=False)
    return buf.getvalue()


def subir(cliente, contenido, nombre="listin.xlsx"):
    return cliente.post("/api/listin/excel/analizar", files={"fichero": (nombre, contenido)})


RUTAS = [
    ("get", "/api/contactos/buscar?q=ana", None),
    ("post", "/api/contactos/comprobar", contacto()),
    ("post", "/api/contactos", contacto()),
    ("put", "/api/contactos/1", contacto()),
    ("post", "/api/listin/excel/confirmar", {"nuevos": [], "decisiones": []}),
]


@pytest.mark.parametrize("metodo,ruta,cuerpo", RUTAS)
def test_todas_las_rutas_requieren_admin(client, metodo, ruta, cuerpo):
    kwargs = {"json": cuerpo} if cuerpo is not None else {}
    assert getattr(client, metodo)(ruta, **kwargs).status_code == 401


def test_analizar_requiere_admin(client):
    assert subir(client, xlsx([])).status_code == 401


def test_comprobar_mismo_nombre_y_repetido(admin):
    ana = admin.post("/api/contactos", json=contacto()).json()
    r = admin.post("/api/contactos/comprobar", json=contacto(despacho="B2")).json()
    assert [c["id"] for c in r["mismo_nombre"]] == [ana["id"]]
    assert r["repetido"] is None
    r = admin.post("/api/contactos/comprobar", json=contacto(nombre="ana", despacho="a1")).json()
    assert r["repetido"]["id"] == ana["id"]


def test_comprobar_excluye_el_propio_al_editar(admin):
    ana = admin.post("/api/contactos", json=contacto()).json()
    r = admin.post(f"/api/contactos/comprobar?excluir_id={ana['id']}", json=contacto()).json()
    assert r == {"mismo_nombre": [], "repetido": None}


def test_crear_formulario_exige_pdi_o_pas(admin):
    assert admin.post("/api/contactos", json=contacto(tipo_personal="Otro")).status_code == 422


def test_crear_formulario_exige_nombre_y_limita_longitud(admin):
    assert admin.post("/api/contactos", json=contacto(nombre="  ")).status_code == 422
    assert admin.post("/api/contactos", json=contacto(despacho="x" * 51)).status_code == 422


def test_crear_repetido_409(admin):
    assert admin.post("/api/contactos", json=contacto()).status_code == 201
    r = admin.post("/api/contactos", json=contacto(nombre="ANA"))
    assert r.status_code == 409
    assert r.json()["detail"] == "El contacto está repetido"


def test_crear_y_editar(admin):
    ana = admin.post("/api/contactos", json=contacto())
    assert ana.status_code == 201
    id_ana = ana.json()["id"]
    r = admin.put(f"/api/contactos/{id_ana}", json=contacto(despacho="B2"))
    assert r.status_code == 200
    assert r.json()["cambiado"] is True and r.json()["contacto"]["despacho"] == "B2"
    r = admin.put(f"/api/contactos/{id_ana}", json=contacto(despacho="B2"))
    assert r.json()["cambiado"] is False
    r = admin.put("/api/contactos/9999", json=contacto())
    assert r.status_code == 404 and r.json()["detail"] == "Contacto no encontrado"


def test_editar_a_repetido_409(admin):
    admin.post("/api/contactos", json=contacto())
    otro = admin.post("/api/contactos", json=contacto(despacho="B2")).json()
    r = admin.put(f"/api/contactos/{otro['id']}", json=contacto())
    assert r.status_code == 409


def test_buscar_por_nombre_completo_y_departamento(admin):
    admin.post("/api/contactos", json=contacto(departamento="Enfermería"))
    admin.post("/api/contactos", json=contacto(nombre="Luis", apellidos="Gil", departamento="Secretaría"))
    assert [c["nombre"] for c in admin.get("/api/contactos/buscar?q=ana ruiz").json()] == ["Ana"]
    assert [c["nombre"] for c in admin.get("/api/contactos/buscar?q=secretar").json()] == ["Luis"]
    assert admin.get("/api/contactos/buscar?q=").status_code == 422


def test_buscar_ignora_acentos(admin):
    admin.post("/api/contactos", json=contacto(nombre="José", apellidos="García"))
    admin.post("/api/contactos", json=contacto(nombre="Luis", apellidos="Gil"))
    assert [c["nombre"] for c in admin.get("/api/contactos/buscar?q=garcia").json()] == ["José"]
    assert [c["nombre"] for c in admin.get("/api/contactos/buscar?q=JOSE GARCÍA").json()] == ["José"]


def test_listin_busqueda_ignora_acentos(admin):
    admin.post("/api/contactos", json=contacto(nombre="José", apellidos="García"))
    admin.post("/api/contactos", json=contacto(nombre="Luis", apellidos="Gil"))
    r = admin.get("/listin", params={"q": "garcia"})
    assert "García" in r.text
    assert "Gil" not in r.text


def test_excel_flujo_completo(admin):
    ana = admin.post("/api/contactos", json=contacto()).json()
    contenido = xlsx(
        [fila_excel(), fila_excel(despacho="B2"), fila_excel(nombre="Luis", apellidos="Gil"), fila_excel(apellidos="")]
    )
    r = subir(admin, contenido)
    assert r.status_code == 200
    analisis = r.json()
    assert analisis["omitidos"] == 1
    assert [n["nombre"] for n in analisis["nuevos"]] == ["Luis"]
    assert analisis["ignoradas"] == [{"fila": 5, "motivo": "Falta el nombre o los apellidos"}]
    conflicto = analisis["conflictos"][0]
    assert conflicto["fila"] == 3
    assert conflicto["sugerido_id"] == ana["id"]
    assert conflicto["campos_distintos"] == {str(ana["id"]): ["despacho"]}

    r = admin.post(
        "/api/listin/excel/confirmar",
        json={
            "nuevos": analisis["nuevos"],
            "decisiones": [{"accion": "actualizar", "datos": conflicto["excel"], "id_destino": ana["id"]}],
        },
    )
    assert r.status_code == 200
    assert r.json() == {"cargados": 2, "omitidos": 0}
    assert admin.get("/api/contactos/buscar?q=ana").json()[0]["despacho"] == "B2"


def test_excel_no_xlsx_400(admin):
    r = subir(admin, b"x", "listin.csv")
    assert r.status_code == 400
    assert r.json()["detail"] == "El fichero debe ser un Excel (.xlsx)"
    r = subir(admin, b"%PDF-1.4", "listin.xlsx")
    assert r.status_code == 400
    assert r.json()["detail"] == "No se pudo leer el fichero Excel"


def test_excel_faltan_columnas_400(admin):
    buf = BytesIO()
    pd.DataFrame([["Ana"]], columns=["Nombre"]).to_excel(buf, index=False)
    r = subir(admin, buf.getvalue())
    assert r.status_code == 400
    assert r.json()["detail"].startswith("Faltan columnas en el Excel: Apellidos")


def test_excel_solo_cabeceras(admin):
    r = subir(admin, xlsx([]))
    assert r.status_code == 200
    assert r.json() == {"nuevos": [], "omitidos": 0, "ignoradas": [], "conflictos": []}


def test_excel_mayor_de_5mb_413(admin):
    r = subir(admin, b"0" * (5 * 1024 * 1024 + 1))
    assert r.status_code == 413
    assert r.json()["detail"] == "El fichero supera 5 MB"


def test_confirmar_actualizar_sin_destino_422(admin):
    r = admin.post(
        "/api/listin/excel/confirmar",
        json={"nuevos": [], "decisiones": [{"accion": "actualizar", "datos": contacto(), "id_destino": None}]},
    )
    assert r.status_code == 422


def test_listin_muestra_boton_y_ventana(client):
    r = client.get("/listin")
    assert r.status_code == 200
    assert "Actualizar contactos" in r.text
    assert "listin_admin.js" in r.text
    assert 'id="dlg-gestion"' in r.text


def test_listin_incluye_sedes_en_datalist(admin):
    admin.post("/api/contactos", json=contacto(sede="Bormujos"))
    r = admin.get("/listin")
    assert '<datalist id="lista-sedes">' in r.text
    assert '<option value="Bormujos">' in r.text


def test_excel_conflicto_incluye_accion_sugerida(admin):
    admin.post("/api/contactos", json=contacto())
    analisis = subir(admin, xlsx([fila_excel(despacho="B2")])).json()
    assert analisis["conflictos"][0]["accion_sugerida"] == "actualizar"


def test_confirmar_informa_de_omitidos(admin):
    ana = admin.post("/api/contactos", json=contacto()).json()
    r = admin.post(
        "/api/listin/excel/confirmar",
        json={"nuevos": [contacto()], "decisiones": [
            {"accion": "actualizar", "datos": contacto(despacho="B2"), "id_destino": ana["id"]},
            {"accion": "actualizar", "datos": contacto(despacho="C3"), "id_destino": ana["id"]},
        ]},
    )
    assert r.json() == {"cargados": 1, "omitidos": 2}


# --- Tipos antiguos cargados desde Excel (revisión final #3) ---


def crear_con_tipo_antiguo(admin, tipo):
    """Como lo dejaría una carga de Excel: POST /contactos/ admite cualquier tipo."""
    r = admin.post("/contactos/", json=contacto(tipo_personal=tipo))
    assert r.status_code == 200
    return r.json()["id"]


def test_editar_conserva_tipo_antiguo(admin):
    id_becario = crear_con_tipo_antiguo(admin, "PTGAS")
    r = admin.put(f"/api/contactos/{id_becario}", json=contacto(tipo_personal="PTGAS", telefono="954000000"))
    assert r.status_code == 200
    assert r.json()["contacto"]["telefono"] == "954000000"


def test_editar_no_admite_tipo_nuevo_distinto_de_pdi_pas(admin):
    ana = admin.post("/api/contactos", json=contacto()).json()
    r = admin.put(f"/api/contactos/{ana['id']}", json=contacto(tipo_personal="Otro"))
    assert r.status_code == 422
    assert r.json()["detail"] == "El tipo debe ser PDI o PAS"


def test_editar_puede_cambiar_tipo_antiguo_a_pdi(admin):
    id_becario = crear_con_tipo_antiguo(admin, "PTGAS")
    r = admin.put(f"/api/contactos/{id_becario}", json=contacto(tipo_personal="PDI"))
    assert r.status_code == 200 and r.json()["contacto"]["tipo_personal"] == "PDI"
