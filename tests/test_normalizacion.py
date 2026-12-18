from app.normalizacion import (
    CAMPOS,
    campos_distintos,
    clave_completa,
    clave_nombre,
    coincide_busqueda,
    limpiar,
    normalizar,
)


def test_normalizar_ignora_mayusculas_acentos_y_espacios():
    assert normalizar("  José   María ") == normalizar("jose maria") == "jose maria"


def test_normalizar_none_y_vacio_son_iguales():
    assert normalizar(None) == normalizar("") == normalizar("   ") == ""


def test_normalizar_conserva_la_enye_como_n():
    assert normalizar("Núñez") == "nunez"


def test_limpiar_opcionales_vacios_a_none_y_conserva_texto():
    d = limpiar(
        {
            "nombre": " José ",
            "apellidos": "Pérez",
            "tipo_personal": "PDI",
            "despacho": "  ",
            "telefono": "",
        }
    )
    assert d["nombre"] == "José"
    assert d["despacho"] is None and d["telefono"] is None and d["sede"] is None
    assert set(d) == set(CAMPOS)


def test_limpiar_obligatorios_vacios_quedan_como_cadena_vacia():
    d = limpiar({"nombre": "Ana", "apellidos": "Ruiz", "tipo_personal": None})
    assert d["tipo_personal"] == ""


def test_claves():
    a = {"nombre": "José", "apellidos": "García", "tipo_personal": "PDI", "sede": "Madrid"}
    b = {
        "nombre": "jose ",
        "apellidos": "GARCIA",
        "tipo_personal": "pdi",
        "sede": "madrid",
        "despacho": "",
    }
    assert clave_nombre(a) == clave_nombre(b)
    assert clave_completa(a) == clave_completa(b)
    assert campos_distintos(a, {**b, "despacho": "B2"}) == ["despacho"]


def test_campos_distintos_acepta_objetos():
    class Obj:
        nombre, apellidos, tipo_personal = "Ana", "Ruiz", "PAS"
        sede = despacho = departamento = cargo = extension = telefono = None

    assert campos_distintos(Obj(), {"nombre": "Ana", "apellidos": "Ruiz", "tipo_personal": "PAS", "sede": "X"}) == ["sede"]


def test_coincide_busqueda_ignora_acentos_y_mayusculas():
    c = {"nombre": "José", "apellidos": "García  López", "departamento": "Enfermería"}
    assert coincide_busqueda(c, "garcia")
    assert coincide_busqueda(c, "JOSE GARCIA")
    assert coincide_busqueda(c, "enfermeria")
    assert coincide_busqueda(c, "garcía lópez")
    assert not coincide_busqueda(c, "martinez")


def test_coincide_busqueda_sin_departamento():
    assert coincide_busqueda({"nombre": "Ana", "apellidos": "Ruiz", "departamento": None}, "ruiz")
