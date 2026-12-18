"""Rutas JSON para gestionar el listín desde /listin. Todas exigen sesión de administración."""

from datetime import date

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile
from sqlalchemy.orm import Session

from . import auth, gestion, models, schemas
from .database import SessionLocal
from .listin_excel import ErrorExcel, leer_excel
from .listin_excel_salida import generar_excel
from .normalizacion import campos_distintos, coincide_busqueda, normalizar

TAMANO_MAXIMO_EXCEL = 5 * 1024 * 1024
TIPO_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


router = APIRouter(prefix="/api", tags=["gestión del listín"], dependencies=[Depends(auth.require_admin)])


@router.get("/contactos/buscar", response_model=list[schemas.Contacto])
def buscar(q: str = Query(min_length=1), db: Session = Depends(get_db)):
    c = models.Contacto
    contactos = db.query(c).order_by(c.apellidos, c.nombre).all()
    return [contacto for contacto in contactos if coincide_busqueda(contacto, q)][:50]


@router.post("/contactos/comprobar", response_model=schemas.Comprobacion)
def comprobar(
    datos: schemas.ContactoCreate,
    excluir_id: int | None = None,
    db: Session = Depends(get_db),
):
    return {
        "mismo_nombre": gestion.mismo_nombre(db, datos, excluir_id=excluir_id),
        "repetido": gestion.identico(db, datos, excluir_id=excluir_id),
    }


@router.post("/contactos", response_model=schemas.Contacto, status_code=201)
def crear(datos: schemas.ContactoFormulario, db: Session = Depends(get_db)):
    try:
        return gestion.crear(db, datos)
    except gestion.Repetido:
        raise HTTPException(409, "El contacto está repetido")


TIPOS_FORMULARIO = ("PDI", "PAS")


@router.put("/contactos/{contacto_id}", response_model=schemas.ResultadoEdicion)
def editar(contacto_id: int, datos: schemas.ContactoCreate, db: Session = Depends(get_db)):
    # Al editar se admite PDI, PAS o el tipo que ya tenía el contacto (puede
    # venir de un Excel con otros valores, p. ej. «PTGAS»), para poder
    # corregir otros campos sin obligar a cambiar el tipo.
    actual = db.get(models.Contacto, contacto_id)
    if actual is None:
        raise HTTPException(404, "Contacto no encontrado")
    if datos.tipo_personal not in TIPOS_FORMULARIO and normalizar(datos.tipo_personal) != normalizar(
        actual.tipo_personal
    ):
        raise HTTPException(422, "El tipo debe ser PDI o PAS")
    try:
        contacto, cambiado = gestion.editar(db, contacto_id, datos)
    except gestion.NoEncontrado:
        raise HTTPException(404, "Contacto no encontrado")
    except gestion.Repetido:
        raise HTTPException(409, "El contacto está repetido")
    return {"contacto": contacto, "cambiado": cambiado}


@router.delete("/contactos/{contacto_id}", status_code=204)
def eliminar(contacto_id: int, db: Session = Depends(get_db)):
    try:
        gestion.eliminar(db, contacto_id)
    except gestion.NoEncontrado:
        raise HTTPException(404, "El contacto ya no existe")


@router.get("/listin/excel/descargar")
def descargar_excel(db: Session = Depends(get_db)):
    contactos = db.query(models.Contacto).order_by(models.Contacto.id).all()
    nombre = f"listin_{date.today().isoformat()}.xlsx"
    return Response(
        generar_excel(contactos),
        media_type=TIPO_XLSX,
        headers={
            "Content-Disposition": f'attachment; filename="{nombre}"',
            "Cache-Control": "no-store",
        },
    )


@router.post("/listin/excel/analizar", response_model=schemas.AnalisisExcel)
async def analizar_excel(fichero: UploadFile = File(...), db: Session = Depends(get_db)):
    if not (fichero.filename or "").lower().endswith(".xlsx"):
        raise HTTPException(400, "El fichero debe ser un Excel (.xlsx)")
    contenido = await fichero.read(TAMANO_MAXIMO_EXCEL + 1)
    if len(contenido) > TAMANO_MAXIMO_EXCEL:
        raise HTTPException(413, "El fichero supera 5 MB")
    try:
        lectura = leer_excel(contenido)
    except ErrorExcel as exc:
        raise HTTPException(400, str(exc))

    analisis = gestion.analizar_excel(db, lectura.filas)
    for conflicto in analisis["conflictos"]:
        conflicto["campos_distintos"] = {
            c.id: campos_distintos(c, conflicto["excel"]) for c in conflicto["existentes"]
        }
    analisis["ignoradas"] = [{"fila": i.fila, "motivo": i.motivo} for i in lectura.ignoradas]
    return analisis


@router.post("/listin/excel/confirmar")
def confirmar_excel(carga: schemas.Carga, db: Session = Depends(get_db)):
    return gestion.aplicar_carga(db, carga.nuevos, carga.decisiones)
