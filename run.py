import uvicorn

if __name__ == "__main__":
    print("Servidor Intranet iniciado en http://127.0.0.1:8000")
    print("Accesible en toda la red local")
    uvicorn.run(
        "app.main:app",
        host="127.0.0.1",
        port=8000,
        reload=False,  # NO usar reload en producción
        workers=1,  # En Windows, usar 1 worker
        log_level="info",
    )
