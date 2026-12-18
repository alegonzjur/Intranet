import pytest


@pytest.mark.parametrize("ruta", ["listin_admin.js", "listin_admin.css", "sty_ind.css"])
def test_el_navegador_comprueba_siempre_si_hay_version_nueva(client, ruta):
    r = client.get(f"/static/{ruta}")
    assert r.status_code == 200
    assert r.headers["cache-control"] == "no-cache"
    # Sin cambios no se vuelve a descargar el fichero
    r = client.get(f"/static/{ruta}", headers={"If-None-Match": r.headers["etag"]})
    assert r.status_code == 304
    assert r.headers["cache-control"] == "no-cache"
