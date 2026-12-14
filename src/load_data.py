
from pathlib import Path
import pandas as pd
from sqlalchemy import text
from database import engine

BASE_DIR = Path(__file__).resolve().parent.parent

FILE_PATH = (
    BASE_DIR / "data" / "processed" / "transactions.csv"
)

BATCH_SIZE = 10000

print("Iniciando carga del Data Warehouse...")

# 1. Cargar datos procesados
df = pd.read_csv(
    FILE_PATH,
    dtype={
        "invoice_id": "string",
        "product_id": "string",
        "customer_id": "Int64"
    },
    parse_dates=["invoice_date"]
)

print(f"Registros disponibles: {len(df):,}")

# Normalizar identificadores de productos
df["product_id"] = (
    df["product_id"]
    .str.strip()
    .str.upper()
)

df["country"] = df["country"].str.strip()

# 2. Preparar dimension de productos
dim_product = (
    df[["product_id", "product_name"]]
    .drop_duplicates(subset=["product_id"])
    .copy()
)

# 3. Preparar dimension de clientes
dim_customer = (
    df[["customer_id"]]
    .dropna()
    .drop_duplicates()
    .copy()
)

dim_customer["known_customer"] = True

# 4. Preparar dimension de paises
dim_country = (
    df[["country"]]
    .drop_duplicates()
    .copy()
)

# 5. Preparar dimension de fechas
fechas = pd.date_range(
    start=df["invoice_date"].min().normalize(),
    end=df["invoice_date"].max().normalize(),
    freq="D"
)

dim_date = pd.DataFrame({"full_date": fechas})

dim_date["date_key"] = (
    dim_date["full_date"]
    .dt.strftime("%Y%m%d")
    .astype(int)
)

dim_date["year"] = dim_date["full_date"].dt.year
dim_date["month"] = dim_date["full_date"].dt.month
dim_date["quarter"] = dim_date["full_date"].dt.quarter
dim_date["day"] = dim_date["full_date"].dt.day

dim_date["day_of_week"] = (
    dim_date["full_date"].dt.day_name()
)

dim_date["year_month"] = (
    dim_date["full_date"].dt.strftime("%Y-%m")
)

dim_date["full_date"] = dim_date["full_date"].dt.date

# 6. Iniciar transaccion de base de datos
with engine.begin() as conn:

    # Evitar cargas duplicadas
    existing = conn.execute(
        text("SELECT COUNT_BIG(*) FROM dbo.fact_transactions")
    ).scalar()

    if existing > 0:
        raise RuntimeError(
            "La tabla de hechos ya contiene registros. "
            "Carga cancelada para evitar duplicados."
        )

    # Cargar dimensiones
    dimensiones = {
        "dim_product": dim_product,
        "dim_customer": dim_customer,
        "dim_country": dim_country,
        "dim_date": dim_date
    }

    for tabla, datos in dimensiones.items():

        datos.to_sql(
            tabla,
            con=conn,
            schema="dbo",
            if_exists="append",
            index=False,
            chunksize=1000
        )

        print(f"{tabla}: {len(datos):,} registros cargados")

    # 7. Obtener claves dimensionales
    productos = pd.read_sql(
        "SELECT product_key, product_id FROM dbo.dim_product",
        conn
    )

    clientes = pd.read_sql(
        "SELECT customer_key, customer_id FROM dbo.dim_customer",
        conn
    )

    paises = pd.read_sql(
        "SELECT country_key, country FROM dbo.dim_country",
        conn
    )

    product_map = productos.set_index(
        "product_id"
    )["product_key"]

    customer_map = (
        clientes.dropna(subset=["customer_id"])
        .set_index("customer_id")["customer_key"]
    )

    country_map = paises.set_index(
        "country"
    )["country_key"]

    unknown_customer = int(
        clientes.loc[
            clientes["customer_id"].isna(),
            "customer_key"
        ].iloc[0]
    )

    # 8. Preparar tabla de hechos
    print("\nPreparando tabla de hechos...")

    df["product_key"] = df["product_id"].map(product_map)

    df["customer_key"] = (
        df["customer_id"]
        .map(customer_map)
        .fillna(unknown_customer)
        .astype(int)
    )

    df["country_key"] = df["country"].map(country_map)

    df["date_key"] = (
        df["invoice_date"]
        .dt.strftime("%Y%m%d")
        .astype(int)
    )

    columnas = [
        "invoice_id",
        "product_key",
        "customer_key",
        "country_key",
        "date_key",
        "invoice_date",
        "quantity",
        "unit_price",
        "total_amount",
        "transaction_type"
    ]

    fact = df[columnas].copy()

    # Validar claves y campos obligatorios
    if fact.isna().any().any():
        raise ValueError(
            "Se encontraron valores nulos en la tabla de hechos."
        )

    # 9. Cargar transacciones por lotes
    total = len(fact)

    print("\nCargando transacciones...")

    for inicio in range(0, total, BATCH_SIZE):

        fin = min(inicio + BATCH_SIZE, total)

        lote = fact.iloc[inicio:fin]

        lote.to_sql(
            "fact_transactions",
            con=conn,
            schema="dbo",
            if_exists="append",
            index=False,
            chunksize=1000
        )

        porcentaje = fin / total * 100

        print(
            f"Progreso: {fin:,}/{total:,} "
            f"({porcentaje:.2f}%)"
        )

    # 10. Validar cantidad de registros
    cargados = conn.execute(
        text("SELECT COUNT_BIG(*) FROM dbo.fact_transactions")
    ).scalar()

    if cargados != total:
        raise RuntimeError(
            "La cantidad de registros cargados no coincide."
        )

print("\n===== CARGA FINALIZADA =====")
print(f"Transacciones cargadas: {cargados:,}")
print("Data Warehouse actualizado correctamente.")
