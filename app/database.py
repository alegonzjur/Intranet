import os
from urllib.parse import quote_plus

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# Las credenciales se leen del fichero .env (no versionado). Ver .env.example
load_dotenv()


def _url_desde_variables() -> str:
    usuario = os.environ["DB_USER"]
    password = os.environ["DB_PASSWORD"]
    host = os.getenv("DB_HOST", "localhost")
    puerto = os.getenv("DB_PORT", "5432")
    nombre = os.environ["DB_NAME"]
    return (
        f"postgresql://{quote_plus(usuario)}:{quote_plus(password)}"
        f"@{host}:{puerto}/{nombre}?client_encoding=utf8"
    )


# DATABASE_URL permite usar otra base de datos (los tests usan SQLite).
# Si no está definida, se construye con las variables DB_* del .env.
DATABASE_URL = os.getenv("DATABASE_URL") or _url_desde_variables()

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()
