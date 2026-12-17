from sqlalchemy.orm import Session
from . import models, schemas, crud
from .database import SessionLocal, engine

from fastapi import FastAPI, Depends, Request, Query
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse


models.Base.metadata.create_all(bind=engine)

app = FastAPI()


app.mount("/static", StaticFiles(directory="app/static"), name="static")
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
    return RedirectResponse(
        url="https://hcm-eu30-preview.hr.cloud.sap/login?company=ordenhospiT1"
    )


@app.get("/listin", response_class=HTMLResponse)
def listin(
    request: Request,
    q: str = Query(None),
    sede: str = Query(None),
    tipo_personal: str = Query(None),
    db: Session = Depends(get_db),
):
    # Comenzar con la query base
    query_db = db.query(models.Contacto)

    # Filtro por texto de búsqueda
    if q:
        query_db = query_db.filter(
            models.Contacto.nombre.ilike(f"%{q}%")
            | models.Contacto.apellidos.ilike(f"%{q}%")
            | models.Contacto.departamento.ilike(f"%{q}%")
        )

    # Filtro por sede
    if sede and sede != "todas":
        query_db = query_db.filter(models.Contacto.sede == sede)

    # Filtro por tipo de personal (PDI/PAS)
    if tipo_personal and tipo_personal != "todos":
        query_db = query_db.filter(models.Contacto.tipo_personal == tipo_personal)

    contactos = query_db.all()

    # Obtener listas únicas para los selectores
    sedes = (
        db.query(models.Contacto.sede).distinct().order_by(models.Contacto.sede).all()
    )
    sedes = [s[0] for s in sedes if s[0]]  # Extraer valores y eliminar nulos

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


@app.post("/contactos/", response_model=schemas.Contacto)
def crear_contacto(contacto: schemas.ContactoCreate, db: Session = Depends(get_db)):
    return crud.create_contacto(db=db, contacto=contacto)
