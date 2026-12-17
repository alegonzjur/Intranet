from sqlalchemy import text, inspect, func, or_
from sqlalchemy.orm import Session
from . import models, schemas, crud
from .database import SessionLocal, engine

from fastapi import FastAPI, Depends, Request, Query
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse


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


@app.get("/debug-connection")
def debug_connection(db: Session = Depends(get_db)):
    try:
        # 1. Ver a qué BD estamos conectados
        result = db.execute(text("SELECT current_database()"))
        current_db = result.scalar()

        # 2. Ver el usuario actual
        result2 = db.execute(text("SELECT current_user"))
        current_user = result2.scalar()

        # 3. Contar registros con SQL directo
        result3 = db.execute(text("SELECT COUNT(*) FROM listin_telefonico"))
        count_sql = result3.scalar()

        # 4. Contar con SQLAlchemy ORM
        count_orm = db.query(models.Contacto).count()

        # 5. Ver las primeras 3 filas con SQL
        result4 = db.execute(
            text("SELECT id, nombre, apellidos FROM listin_telefonico LIMIT 3")
        )
        rows_sql = result4.fetchall()

        # 6. Ver las primeras 3 filas con ORM
        rows_orm = db.query(models.Contacto).limit(3).all()

        return {
            "base_datos_conectada": current_db,
            "usuario_conectado": current_user,
            "count_sql_directo": count_sql,
            "count_orm": count_orm,
            "filas_sql": [
                {"id": r[0], "nombre": r[1], "apellidos": r[2]} for r in rows_sql
            ],
            "filas_orm": [
                {"id": c.id, "nombre": c.nombre, "apellidos": c.apellidos}
                for c in rows_orm
            ],
        }
    except Exception as e:
        import traceback

        return {"error": str(e), "traceback": traceback.format_exc()}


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

    # Filtro por texto de búsqueda
    if q:
        from sqlalchemy import func, or_

        # Concatenar nombre y apellidos para buscar en nombre completo
        nombre_completo = func.concat(
            models.Contacto.nombre, " ", models.Contacto.apellidos
        )

        query_db = query_db.filter(
            or_(
                models.Contacto.nombre.ilike(f"%{q}%"),
                models.Contacto.apellidos.ilike(f"%{q}%"),
                models.Contacto.departamento.ilike(f"%{q}%"),
                nombre_completo.ilike(f"%{q}%"),  # Buscar en nombre completo
            )
        )

    # Filtro por sede
    if sede and sede != "todas":
        query_db = query_db.filter(models.Contacto.sede == sede)

    # Filtro por tipo de personal (PDI/PAS)
    if tipo_personal and tipo_personal != "todos":
        query_db = query_db.filter(models.Contacto.tipo_personal == tipo_personal)

    contactos = query_db.all()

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


@app.get("/test-db")
def test_db(db: Session = Depends(get_db)):
    try:
        # Probar query directa con text()
        result = db.execute(text("SELECT * FROM listin_telefonico"))
        rows = result.fetchall()
        print(f"Query directa encontró {len(rows)} filas")
        if rows:
            print(f"Primera fila: {rows[0]}")
        return {
            "total": len(rows),
            "primera_fila": dict(rows[0]._mapping) if rows else None,
        }
    except Exception as e:
        print(f"ERROR: {e}")
        return {"error": str(e)}


@app.get("/check-tables")
def check_tables(db: Session = Depends(get_db)):
    inspector = inspect(engine)
    tables = inspector.get_table_names(schema="public")

    # Ver también qué esquemas hay
    schemas = db.execute(
        text("SELECT schema_name FROM information_schema.schemata")
    ).fetchall()

    return {"tablas_en_public": tables, "esquemas_disponibles": [s[0] for s in schemas]}


@app.get("/check-model")
def check_model():
    return {
        "tabla_en_modelo": models.Contacto.__tablename__,
        "columnas_en_modelo": [c.name for c in models.Contacto.__table__.columns],
    }


@app.get("/contactos/", response_model=list[schemas.Contacto])
def leer_contactos(skip: int = 0, limit: int = 10, db: Session = Depends(get_db)):
    return crud.get_contactos(db, skip=skip, limit=limit)


@app.post("/contactos/", response_model=schemas.Contacto)
def crear_contacto(contacto: schemas.ContactoCreate, db: Session = Depends(get_db)):
    return crud.create_contacto(db=db, contacto=contacto)
