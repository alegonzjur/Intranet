import pytest

from app import gestion, models
from app.listin_excel import FilaExcel
from app.normalizacion import limpiar
from tests.conftest import contacto


def test_crear_y_repetido_ignora_mayusculas_y_acentos(db):
    gestion.crear(db, contacto())
    with pytest.raises(gestion.Repetido) as exc:
        gestion.crear(db, contacto(nombre="ANA ", sede="madrid"))
    assert exc.value.contacto.nombre == "Ana"
    assert db.query(models.Contacto).count() == 1


def test_crear_guarda_valores_limpios(db):
    c = gestion.crear(db, contacto(nombre="  José ", despacho="", telefono=" "))
    assert (c.nombre, c.despacho, c.telefono) == ("José", None, None)


def test_homonimo_con_otro_despacho_se_crea(db):
    gestion.crear(db, contacto())
    gestion.crear(db, contacto(despacho="B2"))
    assert len(gestion.mismo_nombre(db, contacto())) == 2


def test_mismo_nombre_ignora_acentos_y_excluye_id(db):
    a = gestion.crear(db, contacto(nombre="José"))
    assert [c.id for c in gestion.mismo_nombre(db, contacto(nombre="jose"))] == [a.id]
    assert gestion.mismo_nombre(db, contacto(nombre="jose"), excluir_id=a.id) == []


def test_identico(db):
    a = gestion.crear(db, contacto())
    assert gestion.identico(db, contacto(despacho="a1")).id == a.id
    assert gestion.identico(db, contacto(despacho="B2")) is None
    assert gestion.identico(db, contacto(), excluir_id=a.id) is None


def test_editar_cambia_y_devuelve_true(db):
    a = gestion.crear(db, contacto())
    editado, cambiado = gestion.editar(db, a.id, contacto(despacho="B2"))
    assert cambiado and editado.despacho == "B2"


def test_editar_sin_cambios_devuelve_false(db):
    a = gestion.crear(db, contacto())
    _, cambiado = gestion.editar(db, a.id, contacto(nombre=" Ana "))
    assert cambiado is False


def test_editar_solo_mayusculas_si_es_un_cambio(db):
    a = gestion.crear(db, contacto(nombre="ana"))
    editado, cambiado = gestion.editar(db, a.id, contacto(nombre="Ana"))
    assert cambiado and editado.nombre == "Ana"


def test_editar_a_identico_de_otro_lanza_repetido(db):
    gestion.crear(db, contacto())
    b = gestion.crear(db, contacto(despacho="B2"))
    with pytest.raises(gestion.Repetido):
        gestion.editar(db, b.id, contacto(despacho="A1"))
    db.refresh(b)
    assert b.despacho == "B2"


def test_editar_inexistente_lanza_no_encontrado(db):
    with pytest.raises(gestion.NoEncontrado):
        gestion.editar(db, 9999, contacto())


def _filas(*datos):
    return [FilaExcel(i + 2, limpiar(d)) for i, d in enumerate(datos)]


def test_analizar_clasifica(db):
    ana = gestion.crear(db, contacto())
    luis = contacto(nombre="Luis", apellidos="Gil")
    resultado = gestion.analizar_excel(
        db, _filas(contacto(), contacto(despacho="B2"), luis, luis)
    )
    assert resultado["omitidos"] == 2
    assert len(resultado["conflictos"]) == 1
    conflicto = resultado["conflictos"][0]
    assert conflicto["fila"] == 3
    assert conflicto["sugerido_id"] == ana.id
    assert [c.id for c in conflicto["existentes"]] == [ana.id]
    assert conflicto["excel"]["despacho"] == "B2"
    assert resultado["nuevos"] == [limpiar(luis)]


def test_analizar_sugiere_el_mas_parecido(db):
    gestion.crear(db, contacto(sede="Madrid", despacho="A1"))
    bormujos = gestion.crear(db, contacto(sede="Bormujos", despacho="C3"))
    resultado = gestion.analizar_excel(db, _filas(contacto(sede="Bormujos", despacho="C4")))
    assert resultado["conflictos"][0]["sugerido_id"] == bormujos.id


def test_aplicar_carga_cuenta_anadidos_y_actualizados(db):
    ana = gestion.crear(db, contacto())
    cargados = gestion.aplicar_carga(
        db,
        [contacto(nombre="Luis", apellidos="Gil")],
        [{"accion": "actualizar", "datos": contacto(despacho="B2"), "id_destino": ana.id}],
    )
    assert cargados == {"cargados": 2, "omitidos": 0}
    db.refresh(ana)
    assert ana.despacho == "B2"
    assert db.query(models.Contacto).count() == 2


def test_aplicar_carga_anadir_como_nuevo_y_descartar(db):
    gestion.crear(db, contacto())
    cargados = gestion.aplicar_carga(
        db,
        [],
        [
            {"accion": "anadir", "datos": contacto(despacho="B2"), "id_destino": None},
            {"accion": "descartar", "datos": contacto(despacho="C3"), "id_destino": None},
        ],
    )
    assert cargados == {"cargados": 1, "omitidos": 0}
    assert db.query(models.Contacto).count() == 2


def test_aplicar_carga_omite_lo_que_aparecio_entre_analizar_y_confirmar(db):
    luis = contacto(nombre="Luis", apellidos="Gil")
    analisis = gestion.analizar_excel(db, _filas(luis))
    gestion.crear(db, luis)
    assert gestion.aplicar_carga(db, analisis["nuevos"], []) == {"cargados": 0, "omitidos": 1}
    assert db.query(models.Contacto).filter_by(nombre="Luis").count() == 1


def test_aplicar_carga_actualizar_que_dejaria_repetido_se_omite(db):
    gestion.crear(db, contacto())
    b = gestion.crear(db, contacto(despacho="B2"))
    cargados = gestion.aplicar_carga(
        db, [], [{"accion": "actualizar", "datos": contacto(), "id_destino": b.id}]
    )
    assert cargados == {"cargados": 0, "omitidos": 1}
    db.refresh(b)
    assert b.despacho == "B2"


def test_aplicar_carga_actualizar_destino_inexistente_se_omite(db):
    assert (
        gestion.aplicar_carga(
            db, [], [{"accion": "actualizar", "datos": contacto(), "id_destino": 9999}]
        )
        == {"cargados": 0, "omitidos": 1}
    )


def test_aplicar_carga_es_atomica(db, monkeypatch):
    """Si falla una fila a mitad de la carga, no se guarda ninguna."""
    flush_original = db.flush
    llamadas = {"n": 0}

    def flush_que_falla_la_segunda_vez(*args, **kwargs):
        llamadas["n"] += 1
        if llamadas["n"] == 2:
            raise RuntimeError("fallo simulado de la base de datos")
        return flush_original(*args, **kwargs)

    monkeypatch.setattr(db, "flush", flush_que_falla_la_segunda_vez)
    with pytest.raises(RuntimeError, match="fallo simulado"):
        gestion.aplicar_carga(
            db,
            [contacto(nombre="Luis", apellidos="Gil"), contacto(nombre="Eva", apellidos="Sanz")],
            [],
        )
    monkeypatch.undo()
    assert db.query(models.Contacto).count() == 0


# --- Homónimos: no sobrescribir a otra persona con el mismo nombre (revisión final #1) ---


def test_analizar_homonimo_nuevo_cuando_el_existente_ya_esta_en_el_excel(db):
    """Madrid/1 está en el Excel tal cual; Sevilla/5 es otra persona: se sugiere añadir."""
    madrid = gestion.crear(db, contacto(sede="Madrid", despacho="1"))
    resultado = gestion.analizar_excel(
        db, _filas(contacto(sede="Sevilla", despacho="5"), contacto(sede="Madrid", despacho="1"))
    )
    conflicto = resultado["conflictos"][0]
    assert conflicto["accion_sugerida"] == "anadir"
    assert conflicto["sugerido_id"] == madrid.id


def test_analizar_dos_homonimos_contra_un_existente(db):
    """Solo la primera fila puede proponer actualizar el único existente."""
    gestion.crear(db, contacto(sede="Madrid", despacho="1"))
    resultado = gestion.analizar_excel(
        db, _filas(contacto(sede="Madrid", despacho="2"), contacto(sede="Sevilla", despacho="5"))
    )
    assert [c["accion_sugerida"] for c in resultado["conflictos"]] == ["actualizar", "anadir"]


def test_analizar_sugiere_otro_candidato_libre(db):
    madrid = gestion.crear(db, contacto(sede="Madrid", despacho="1"))
    sevilla = gestion.crear(db, contacto(sede="Sevilla", despacho="5"))
    resultado = gestion.analizar_excel(
        db, _filas(contacto(sede="Madrid", despacho="2"), contacto(sede="Madrid", despacho="3"))
    )
    primero, segundo = resultado["conflictos"]
    assert (primero["sugerido_id"], primero["accion_sugerida"]) == (madrid.id, "actualizar")
    assert (segundo["sugerido_id"], segundo["accion_sugerida"]) == (sevilla.id, "actualizar")


def test_aplicar_carga_solo_una_actualizacion_por_contacto(db):
    ana = gestion.crear(db, contacto(sede="Madrid", despacho="1"))
    resultado = gestion.aplicar_carga(
        db,
        [],
        [
            {"accion": "actualizar", "datos": contacto(sede="Madrid", despacho="2"), "id_destino": ana.id},
            {"accion": "actualizar", "datos": contacto(sede="Sevilla", despacho="5"), "id_destino": ana.id},
        ],
    )
    assert resultado == {"cargados": 1, "omitidos": 1}
    db.refresh(ana)
    assert (ana.sede, ana.despacho) == ("Madrid", "2")
    assert db.query(models.Contacto).count() == 1
