
import os
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

# Cargar variables de entorno
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

SERVER = os.getenv("DB_SERVER")
DATABASE = os.getenv("DB_NAME")
DRIVER = os.getenv("DB_DRIVER")

# Configurar conexion con autenticacion de Windows
connection_url = URL.create(
    "mssql+pyodbc",
    host=SERVER,
    database=DATABASE,
    query={
        "driver": DRIVER,
        "Trusted_Connection": "yes"
    }
)

# Crear motor de conexion
engine = create_engine(
    connection_url,
    pool_pre_ping=True,
    fast_executemany=True
)


def test_connection():
    try:
        with engine.connect() as connection:

            result = connection.execute(
                text("SELECT DB_NAME()")
            )

            database_name = result.scalar()

            print("Conexion exitosa a SQL Server.")
            print(f"Servidor: {SERVER}")
            print(f"Base de datos: {database_name}")

    except Exception as error:
        print("Error de conexion:")
        print(error)
        raise


if __name__ == "__main__":
    test_connection()
