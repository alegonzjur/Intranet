"""Acceso de administración con una contraseña única (ADMIN_PASSWORD en .env).

Al acertar la contraseña se guarda en la sesión (cookie firmada con SECRET_KEY)
el momento del login. La sesión vale DURACION_SESION segundos desde ese
momento, aunque se siga usando.
"""

import os
import secrets
import time

from dotenv import load_dotenv
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

DURACION_SESION = 8 * 3600


def ahora() -> float:
    return time.time()


def cargar_config() -> tuple[str, str]:
    """Devuelve (ADMIN_PASSWORD, SECRET_KEY). Sin ellas la aplicación no debe arrancar."""
    load_dotenv()
    valores = []
    for variable in ("ADMIN_PASSWORD", "SECRET_KEY"):
        valor = os.getenv(variable, "")
        if not valor:
            raise RuntimeError(f"Falta la variable {variable} en el fichero .env")
        valores.append(valor)
    return valores[0], valores[1]


def es_admin(request: Request) -> bool:
    desde = request.session.get("admin_desde")
    return isinstance(desde, (int, float)) and 0 <= ahora() - desde < DURACION_SESION


def require_admin(request: Request) -> None:
    if not es_admin(request):
        raise HTTPException(401, "Sesión de administración no válida o caducada")


class Login(BaseModel):
    password: str


router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.post("/login")
def login(datos: Login, request: Request):
    password, _ = cargar_config()
    if not secrets.compare_digest(datos.password.encode(), password.encode()):
        raise HTTPException(401, "Contraseña incorrecta")
    request.session["admin_desde"] = ahora()
    return {"admin": True}


@router.post("/logout")
def logout(request: Request):
    request.session.clear()
    return {"admin": False}


@router.get("/estado")
def estado(request: Request):
    return {"admin": es_admin(request)}
