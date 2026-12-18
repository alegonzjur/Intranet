from io import BytesIO

import pandas as pd
import pytest

from app.listin_excel import ErrorExcel, Ignorada, leer_excel

CABECERAS = ["Nombre", "Apellidos", "Tipo", "Sede", "Despacho", "Departamento", "Cargo", "Extensión", "Teléfono"]


def fila(**kw):
    base = {c: "" for c in CABECERAS}
    base.update({"Nombre": "Ana", "Apellidos": "Ruiz", "Tipo": "PAS"})
    base.update(kw)
    return base


def xlsx(filas, columnas=None):
    df = pd.DataFrame(filas, columns=columnas or CABECERAS)
    buf = BytesIO()
    df.to_excel(buf, index=False)
    return buf.getvalue()


def test_lee_y_limpia_filas():
    contenido = xlsx(
        [
            {
                "Nombre": " Ana ",
                "Apellidos": "Ruiz",
                "Tipo": "PAS",
                "Sede": "Madrid",
                "Despacho": "",
                "Departamento": "X",
                "Cargo": "",
                "Extensión": "1234.0",
                "Teléfono": "954 00 00 00",
            }
        ]
    )
    lectura = leer_excel(contenido)
    assert lectura.ignoradas == []
    assert lectura.filas[0].fila == 2
    assert lectura.filas[0].datos == {
        "nombre": "Ana",
        "apellidos": "Ruiz",
        "tipo_personal": "PAS",
        "sede": "Madrid",
        "despacho": None,
        "departamento": "X",
        "cargo": None,
        "extension": "1234",
        "telefono": "954 00 00 00",
    }


def test_extension_numerica_de_excel_pierde_el_punto_cero():
    df = pd.DataFrame([fila()])
    df["Extensión"] = [1234.0]
    buf = BytesIO()
    df.to_excel(buf, index=False)
    assert leer_excel(buf.getvalue()).filas[0].datos["extension"] == "1234"


def test_cabeceras_con_espacios_y_mayusculas_se_aceptan():
    columnas = [" NOMBRE ", "apellidos", "TIPO", "sede", "Despacho", "DEPARTAMENTO", "cargo", "EXTENSION", " teléfono"]
    contenido = xlsx([["Ana", "Ruiz", "PAS", "", "", "", "", "", ""]], columnas)
    lectura = leer_excel(contenido)
    assert len(lectura.filas) == 1
    assert lectura.filas[0].datos["nombre"] == "Ana"


def test_faltan_columnas():
    columnas = [c for c in CABECERAS if c not in ("Cargo", "Teléfono")]
    with pytest.raises(ErrorExcel, match="Faltan columnas en el Excel: Cargo, Teléfono"):
        leer_excel(xlsx([], columnas))


def test_fichero_no_excel():
    with pytest.raises(ErrorExcel, match="No se pudo leer el fichero Excel"):
        leer_excel(b"Nombre;Apellidos\nAna;Ruiz")


def test_solo_cabeceras_devuelve_vacio():
    lectura = leer_excel(xlsx([]))
    assert lectura.filas == [] and lectura.ignoradas == []


def test_filas_totalmente_vacias_se_descartan_en_silencio():
    lectura = leer_excel(xlsx([fila(), {c: "" for c in CABECERAS}, fila(Nombre="Luis")]))
    assert [f.fila for f in lectura.filas] == [2, 4]
    assert lectura.ignoradas == []


def test_fila_sin_apellidos_ignorada_con_numero_de_fila():
    lectura = leer_excel(xlsx([fila(), fila(Apellidos="")]))
    assert len(lectura.filas) == 1
    assert lectura.ignoradas == [Ignorada(3, "Falta el nombre o los apellidos")]


def test_campo_demasiado_largo_ignorado():
    lectura = leer_excel(xlsx([fila(Despacho="x" * 51)]))
    assert lectura.filas == []
    assert lectura.ignoradas == [Ignorada(2, "El campo «despacho» supera 50 caracteres")]


def test_tipo_se_acepta_tal_cual():
    lectura = leer_excel(xlsx([fila(Tipo="Becario"), fila(Nombre="Luis", Tipo="")]))
    assert [f.datos["tipo_personal"] for f in lectura.filas] == ["Becario", ""]
