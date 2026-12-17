import sys
import pandas as pd
import psycopg2
from psycopg2.extras import execute_values
from datetime import datetime
import os
from dotenv import load_dotenv

# =====================================================
# CONFIGURACIÓN DE LA BASE DE DATOS
# =====================================================
# Se lee del mismo fichero .env que usa app/database.py (ver .env.example)
load_dotenv()

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "database": os.environ["DB_NAME"],
    "user": os.environ["DB_USER"],
    "password": os.environ["DB_PASSWORD"],
    "port": int(os.getenv("DB_PORT", "5432")),
}

# =====================================================
# MAPEO DE COLUMNAS
# =====================================================
# Nombres de las columnas tal y como aparecen en el Excel
COLUMNAS_EXCEL = [
    "Nombre",
    "Apellidos",
    "Tipo",
    "Sede",
    "Despacho",
    "Departamento",
    "Cargo",
    "Extensión",
    "Teléfono",
]

# Columna del Excel -> columna de la base de datos
MAPEO_COLUMNAS = {
    "Nombre": "nombre",
    "Apellidos": "apellidos",
    "Tipo": "tipo_personal",
    "Sede": "sede",
    "Despacho": "despacho",
    "Departamento": "departamento",
    "Cargo": "cargo",
    "Extensión": "extension",
    "Teléfono": "telefono",
}

# Campos que se guardan como texto ('' si están vacíos)
CAMPOS_TEXTO = [
    "nombre",
    "apellidos",
    "tipo_personal",
    "sede",
    "despacho",
    "departamento",
    "cargo",
]

# Campos que se guardan como NULL si están vacíos
CAMPOS_NULABLES = ["extension", "telefono"]

# Orden de las columnas en el INSERT
COLUMNAS_BD = CAMPOS_TEXTO + CAMPOS_NULABLES


# =====================================================
# LIMPIEZA DE DATOS
# =====================================================
def limpiar_nulable(valor):
    """
    Limpia extensión y teléfono:
    - Devuelve None si el valor está vacío (se inserta NULL en la BD).
    - Elimina el sufijo '.0' que Excel añade a los números
      (solo si el valor es puramente numérico).
    """
    if pd.isna(valor):
        return None
    valor = str(valor).strip()
    if valor.lower() in ("", "nan", "none"):
        return None
    # "954123456.0" -> "954123456"
    if valor.endswith(".0") and valor[:-2].isdigit():
        valor = valor[:-2]
    return valor


def leer_excel(ruta_archivo):
    """
    Lee el archivo Excel y retorna un DataFrame limpio
    """
    print(f"📖 Leyendo archivo: {ruta_archivo}")

    # Leer TODO como texto: conserva prefijos (+34), ceros iniciales
    # y evita que los números se conviertan en float (1234 -> 1234.0)
    df = pd.read_excel(ruta_archivo, dtype=str)

    print(f"✅ Archivo leído correctamente")
    print(f"   - Filas encontradas: {len(df)}")

    # Verificar que todas las columnas necesarias están presentes
    columnas_faltantes = set(COLUMNAS_EXCEL) - set(df.columns)
    if columnas_faltantes:
        print(f"⚠️  ADVERTENCIA: Faltan las siguientes columnas: {columnas_faltantes}")
        respuesta = input("¿Deseas continuar de todas formas? (s/n): ")
        if respuesta.lower() != "s":
            sys.exit(1)

    # Renombrar columnas según el mapeo
    df = df.rename(columns=MAPEO_COLUMNAS)

    # 1. Eliminar filas completamente vacías
    df = df.dropna(how="all")

    # 2. Crear las columnas que falten en el Excel
    for col in COLUMNAS_BD:
        if col not in df.columns:
            df[col] = None

    # 3. Campos de texto: vacío -> ''
    for col in CAMPOS_TEXTO:
        df[col] = (
            df[col]
            .fillna("")
            .astype(str)
            .str.strip()
            .replace(["nan", "NaN", "None"], "")
        )

    # 4. Extensión y teléfono: vacío -> None (NULL en BD)
    for col in CAMPOS_NULABLES:
        df[col] = df[col].apply(limpiar_nulable).astype(object)

    # 5. Eliminar filas donde nombre o apellidos estén vacíos
    df = df[(df["nombre"] != "") & (df["apellidos"] != "")]

    print(f"✅ Datos procesados: {len(df)} filas válidas")
    print(f"   - Con extensión: {df['extension'].notna().sum()}")
    print(f"   - Con teléfono: {df['telefono'].notna().sum()}")
    return df


# =====================================================
# BASE DE DATOS
# =====================================================
def conectar_bd():
    print("\n🔌 Conectando a la base de datos...")
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        print("✅ Conexión establecida correctamente")
        return conn
    except Exception as e:
        print(f"❌ Error al conectar a la base de datos: {e}")
        sys.exit(1)


def limpiar_tabla(conn):
    print("\n🗑️  ¿Deseas limpiar la tabla antes de importar? (s/n): ", end="")
    respuesta = input()
    if respuesta.lower() == "s":
        try:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM listin_telefonico;")
            cursor.execute("ALTER SEQUENCE listin_telefonico_id_seq RESTART WITH 1;")
            conn.commit()
            cursor.close()
            print(f"✅ Tabla limpiada")
        except Exception as e:
            print(f"❌ Error al limpiar la tabla: {e}")
            conn.rollback()
            sys.exit(1)


def importar_datos(conn, df):
    print(f"\n📥 Importando {len(df)} registros...")
    try:
        cursor = conn.cursor()

        # Convertir a tuplas de tipos nativos de Python.
        # Cualquier NaN residual se convierte en None para que psycopg2 inserte NULL
        valores = [
            tuple(None if pd.isna(v) else v for v in fila)
            for fila in df[COLUMNAS_BD].itertuples(index=False, name=None)
        ]

        query = f"""
            INSERT INTO listin_telefonico
            ({', '.join(COLUMNAS_BD)})
            VALUES %s
        """

        execute_values(cursor, query, valores)
        conn.commit()
        count = cursor.rowcount
        cursor.close()
        print(f"✅ Importación completada: {len(df)} registros procesados")
        return count
    except Exception as e:
        print(f"❌ Error durante la importación: {e}")
        print(f"   Detalles: {type(e).__name__}")
        conn.rollback()
        sys.exit(1)


def verificar_importacion(conn):
    print("\n🔍 Verificando importación...")
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM listin_telefonico;")
        print(f"   - Total de registros en BD: {cursor.fetchone()[0]}")

        cursor.execute("SELECT COUNT(*) FROM listin_telefonico WHERE telefono IS NOT NULL;")
        print(f"   - Registros con teléfono: {cursor.fetchone()[0]}")

        # Control de calidad: no debería quedar ningún valor con '.0'
        cursor.execute(
            "SELECT COUNT(*) FROM listin_telefonico "
            "WHERE extension LIKE '%.0' OR telefono LIKE '%.0';"
        )
        con_decimal = cursor.fetchone()[0]
        if con_decimal:
            print(f"   ⚠️  Registros con '.0' en extensión/teléfono: {con_decimal}")
        cursor.close()
    except Exception as e:
        print(f"⚠️  Error en la verificación: {e}")


# =====================================================
# MAIN
# =====================================================
def main():
    print("=" * 60)
    print("  IMPORTADOR DE LISTÍN TELEFÓNICO")
    print("=" * 60)

    if len(sys.argv) < 2:
        print("\n❌ Error: Debes proporcionar la ruta del archivo Excel")
        sys.exit(1)

    ruta_archivo = sys.argv[1]
    if not os.path.exists(ruta_archivo):
        print(f"\n❌ Error: El archivo '{ruta_archivo}' no existe")
        sys.exit(1)

    df = leer_excel(ruta_archivo)
    conn = conectar_bd()
    limpiar_tabla(conn)
    importar_datos(conn, df)
    verificar_importacion(conn)
    conn.close()

    print("\n" + "=" * 60)
    print("  ✅ PROCESO COMPLETADO EXITOSAMENTE")
    print("=" * 60)


if __name__ == "__main__":
    main()