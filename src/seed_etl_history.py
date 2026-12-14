
from pathlib import Path
import pandas as pd
from sqlalchemy import text
from database import engine

BASE_DIR = Path(__file__).resolve().parent.parent

FILE_PATH = (
    BASE_DIR / "data" / "processed" / "transactions.csv"
)

print("Preparando registro del historico...")

# 1. Leer las huellas digitales
df = pd.read_csv(
    FILE_PATH,
    usecols=["source_row_hash"],
    dtype={"source_row_hash": "string"}
)

# 2. Validar integridad
if df.empty:
    raise ValueError("El archivo no contiene registros.")

if df["source_row_hash"].isna().any():
    raise ValueError("Hay hashes nulos.")

if df["source_row_hash"].duplicated().any():
    raise ValueError("Hay hashes duplicados.")

total = len(df)

print(f"Hashes preparados: {total:,}")

# 3. Registrar el historico sin tocar las ventas
with engine.begin() as conn:

    fact_count = conn.execute(
        text("""
            SELECT COUNT_BIG(*)
            FROM dbo.fact_transactions
        """)
    ).scalar()

    if fact_count != total:
        raise RuntimeError(
            "El numero de registros del CSV "
            "no coincide con el historico SQL."
        )

    existing = conn.execute(
        text("""
            SELECT COUNT_BIG(*)
            FROM dbo.etl_processed_rows
        """)
    ).scalar()

    if existing != 0:
        raise RuntimeError(
            "La tabla de control ya contiene datos. "
            "Se cancela para evitar duplicados."
        )

    history = pd.DataFrame({
        "source_row_hash": df["source_row_hash"],
        "source_file": "online_retail_II.xlsx"
    })

    history.to_sql(
        "etl_processed_rows",
        con=conn,
        schema="dbo",
        if_exists="append",
        index=False,
        chunksize=10000
    )

    registered = conn.execute(
        text("""
            SELECT COUNT_BIG(*)
            FROM dbo.etl_processed_rows
        """)
    ).scalar()

    if registered != total:
        raise RuntimeError(
            "La cantidad de hashes registrados no coincide."
        )

print("\n===== HISTORICO REGISTRADO =====")
print(f"Transacciones identificadas: {registered:,}")
print("No se modificaron las ventas historicas.")
