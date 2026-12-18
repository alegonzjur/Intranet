from sqlalchemy import text, inspect, func, or_
from sqlalchemy.orm import Session
from . import models, schemas, crud, auth, gestion, rutas_gestion
from .database import SessionLocal, engine
from .normalizacion import coincide_busqueda

from fastapi import FastAPI, Depends, HTTPException, Request, Query
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse
from starlette.middleware.sessions import SessionMiddleware

# Sin ADMIN_PASSWORD y SECRET_KEY en el .env la aplicación no arranca
ADMIN_PASSWORD, SECRET_KEY = auth.cargar_config()

models.Base.metadata.create_all(bind=engine)

# AÑADIR ESTO PARA DEBUG
print("=" * 50)
print("VERIFICANDO CONFIGURACIÓN DE BD")
from sqlalchemy import inspect

inspector = inspect(engine)
print(f"Tablas en la BD: {inspector.get_table_names()}")
print(f"Esquema actual: {inspector.default_schema_name}")
print("=" * 50)

app = FastAPI()
app.add_middleware(
    SessionMiddleware,
    secret_key=SECRET_KEY,
    max_age=auth.DURACION_SESION,
    same_site="lax",
    https_only=False,
)
app.include_router(auth.router)
app.include_router(rutas_gestion.router)


class Estaticos(StaticFiles):
    """Ficheros estáticos que el navegador revalida siempre.

    Sin Cache-Control, el navegador puede usar durante horas un JavaScript
    antiguo con el HTML nuevo tras actualizar la aplicación.
    """

    def file_response(self, *args, **kwargs):
        respuesta = super().file_response(*args, **kwargs)
        respuesta.headers["Cache-Control"] = "no-cache"
        return respuesta


app.mount("/static", Estaticos(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")


# Dependencia para obtener sesión de BD
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


from fastapi import Request, Query


@app.get("/", response_class=HTMLResponse)
def hub(request: Request):
    return templates.TemplateResponse("hub.html", {"request": request})


@app.get("/back", response_class=RedirectResponse)
def back(request: Request):
    return templates.TemplateResponse("hub.html", {"request": request})


@app.get("/comillas", response_class=HTMLResponse)
def comillas():
    return RedirectResponse(url="https://www.comillas.edu/intranet-comillas/")


@app.get("/esemtia", response_class=RedirectResponse)
def esemtia():
    return RedirectResponse(url="https://edu.esemtia.com/LoginEsemtia.aspx")


@app.get("/flexoh", response_class=RedirectResponse)
def flexoh():
    return RedirectResponse(
        url="https://app.flexoh.com/?utm_campaign=lanzamiento-fsjd&utm_medium=email&utm_source=acumbamail"
    )


@app.get("/campusvirtual", response_class=RedirectResponse)
def portal_empleado():
    return RedirectResponse(url="https://campusbormujos.sjd.es/reservas/calendario")


@app.get("/gestor_doc", response_class=RedirectResponse)
def gestor_doc():
    return RedirectResponse(url="https://fundacionsjd.org/gestordocumental/")


@app.get("/oracle", response_class=RedirectResponse)
def oracle():
    return RedirectResponse(url="http://ebs12.sjd.es:8000/OA_HTML/AppsLocalLogin.jsp")


@app.get("/aturnos", response_class=RedirectResponse)
def aturnos():
    return RedirectResponse(url="https://www.aturnos.com/es")


@app.get("/portal_empleado", response_class=RedirectResponse)
def portal_empleado():
    return RedirectResponse(url="https://portaldelempleado.sjd.es/")

@app.get("/entrevistas", response_class=RedirectResponse)
def entrevistas():
    return RedirectResponse(url="http://172.28.110.10:5000/login")

@app.get("/controlformacion", response_class=RedirectResponse)
def controlformacion():
    return RedirectResponse(url="http://172.28.110.10:8003/login")


@app.get("/noticias", response_class=RedirectResponse)
def noticias():
    return RedirectResponse(
        url="https://hsjd.acblnk.com/show/3691942/Cc4l1NVd3WWB03PeLIuMhXijvLXaJACoY14Vf5BPMtOJOdk5L/fd6e675e558ba3ab4102a3e8043b7750/"
    )


@app.get("/listin", response_class=HTMLResponse)
def listin(
    request: Request,
    q: str = Query(None),
    sede: str = Query(None),
    tipo_personal: str = Query(None),
    db: Session = Depends(get_db),
):
    print("=" * 50)
    print("INICIANDO ENDPOINT /listin")
    print(f"Parámetros: q={q}, sede={sede}, tipo_personal={tipo_personal}")

    # Comenzar con la query base
    query_db = db.query(models.Contacto)

    # Filtro por sede
    if sede and sede != "todas":
        query_db = query_db.filter(models.Contacto.sede == sede)

    # Filtro por tipo de personal (PDI/PAS)
    if tipo_personal and tipo_personal != "todos":
        query_db = query_db.filter(models.Contacto.tipo_personal == tipo_personal)

    contactos = query_db.all()

    # Filtro por texto: nombre, apellidos, nombre completo o departamento,
    # sin distinguir mayúsculas ni acentos ("garcia" encuentra a "García")
    if q:
        contactos = [c for c in contactos if coincide_busqueda(c, q)]

    print(f"Total contactos encontrados: {len(contactos)}")
    if contactos:
        print(f"Primer contacto: {contactos[0].__dict__}")
    else:
        print("NO SE ENCONTRARON CONTACTOS")

    # Obtener listas únicas para los selectores
    sedes = (
        db.query(models.Contacto.sede).distinct().order_by(models.Contacto.sede).all()
    )
    sedes = [s[0] for s in sedes if s[0]]

    print(f"Sedes disponibles: {sedes}")
    print("=" * 50)

    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "contactos": contactos,
            "sedes": sedes,
            "q": q,
            "sede_seleccionada": sede,
            "tipo_personal_seleccionado": tipo_personal,
        },
    )


@app.get("/contactos/", response_model=list[schemas.Contacto])
def leer_contactos(skip: int = 0, limit: int = 10, db: Session = Depends(get_db)):
    return crud.get_contactos(db, skip=skip, limit=limit)


@app.post(
    "/contactos/",
    response_model=schemas.Contacto,
    dependencies=[Depends(auth.require_admin)],
)
def crear_contacto(contacto: schemas.ContactoCreate, db: Session = Depends(get_db)):
    try:
        return gestion.crear(db, contacto)
    except gestion.Repetido:
        raise HTTPException(409, "El contacto está repetido")
