from pathlib import Path
import hashlib
import pandas as pd
import numpy as np
import sys

# Rutas del proyecto
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

INPUT_FILE = (
    Path(sys.argv[1]) if len(sys.argv) > 1
    else DATA_DIR / "online_retail_II.xlsx"
)
OUTPUT_DIR = DATA_DIR / "processed"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

print("Cargando dataset original...")

# 1. Extracción de datos
if INPUT_FILE.suffix.lower() == ".csv":
    df = pd.read_csv(INPUT_FILE)
else:
    excel = pd.ExcelFile(INPUT_FILE)
    df = pd.concat(
        [pd.read_excel(excel, sheet_name=hoja) for hoja in excel.sheet_names],
        ignore_index=True
    )

registros_originales = len(df)

# 2. Estandarizar nombres de columnas
df = df.rename(columns={
    "Invoice": "invoice_id",
    "StockCode": "product_id",
    "Description": "product_name",
    "Quantity": "quantity",
    "InvoiceDate": "invoice_date",
    "Price": "unit_price",
    "Customer ID": "customer_id",
    "Country": "country"
})

# 3. Eliminar duplicados exactos
duplicados = df.duplicated().sum()
df = df.drop_duplicates().copy()

# 4. Estandarizar tipos de datos
df["invoice_id"] = df["invoice_id"].astype("string")
df["product_id"] = df["product_id"].astype("string")
df["customer_id"] = df["customer_id"].astype("Int64")

df["invoice_date"] = pd.to_datetime(
    df["invoice_date"]
)

# 5. Limpiar textos
df["invoice_id"] = df["invoice_id"].str.strip()
df["product_id"] = (
    df["product_id"]
    .str.strip()
    .str.upper()
)

df["product_name"] = (
    df["product_name"]
    .astype("string")
    .str.strip()
    .str.upper()
    .replace("", pd.NA)
)

df["country"] = df["country"].str.strip()

# 6. Recuperar descripciones faltantes
catalogo = (
    df.dropna(subset=["product_name"])
    .drop_duplicates(subset=["product_id"])
    .set_index("product_id")["product_name"]
)

df["product_name"] = df["product_name"].fillna(
    df["product_id"].map(catalogo)
)

df["product_name"] = df["product_name"].fillna(
    "UNKNOWN PRODUCT"
)

# 7. Identificar clientes conocidos
df["known_customer"] = df["customer_id"].notna()

# 8. Clasificar transacciones
condiciones = [
    df["unit_price"] <= 0,
    df["invoice_id"].str.upper().str.startswith("C"),
    df["quantity"] < 0,
    df["quantity"] == 0
]

clasificaciones = [
    "invalid_price",
    "cancellation",
    "negative_quantity",
    "invalid_quantity"
]

df["transaction_type"] = np.select(
    [c.to_numpy(dtype=bool, na_value=False)
     for c in condiciones],
    clasificaciones,
    default="sale"
)

# 9. Calcular importe de cada transacción
df["total_amount"] = (
    df["quantity"] * df["unit_price"]
).round(2)

# 10. Crear variables temporales
df["year"] = df["invoice_date"].dt.year
df["month"] = df["invoice_date"].dt.month
df["quarter"] = df["invoice_date"].dt.quarter
df["day"] = df["invoice_date"].dt.day
df["day_of_week"] = df["invoice_date"].dt.day_name()
df["hour"] = df["invoice_date"].dt.hour

df["year_month"] = (
    df["invoice_date"]
    .dt.to_period("M")
    .astype(str)
)

# 10.1 Identificar univocamente cada transaccion

def generar_hash(fila):
    valores = [
        str(fila["invoice_id"]).strip(),
        str(fila["product_id"]).strip().upper(),
        str(fila["product_name"]).strip().upper(),
        fila["invoice_date"].isoformat(timespec="seconds"),
        str(int(fila["quantity"])),
        f"{float(fila['unit_price']):.4f}",
        str(fila["customer_id"])
        if pd.notna(fila["customer_id"])
        else "UNKNOWN",
        str(fila["country"]).strip(),
        str(fila["transaction_type"])
    ]

    contenido = "|".join(valores)

    return hashlib.sha256(
        contenido.encode("utf-8")
    ).hexdigest()


df["source_row_hash"] = df.apply(
    generar_hash,
    axis=1
)

# 11. Separar ventas, cancelaciones y ajustes
sales = df[
    df["transaction_type"] == "sale"
].copy()

cancellations = df[
    df["transaction_type"] == "cancellation"
].copy()

adjustments = df[
    ~df["transaction_type"].isin(
        ["sale", "cancellation"]
    )
].copy()

# 12. Exportar archivos procesados
df.to_csv(
    OUTPUT_DIR / "transactions.csv",
    index=False
)

sales.to_csv(
    OUTPUT_DIR / "sales.csv",
    index=False
)

cancellations.to_csv(
    OUTPUT_DIR / "cancellations.csv",
    index=False
)

adjustments.to_csv(
    OUTPUT_DIR / "adjustments.csv",
    index=False
)

# 13. Reporte de calidad de datos
print("\n===== REPORTE DE LIMPIEZA =====")

print(f"Registros originales: {registros_originales:,}")
print(f"Duplicados eliminados: {duplicados:,}")
print(f"Registros procesados: {len(df):,}")
print(f"Registros de venta: {len(sales):,}")
print(f"Cancelaciones: {len(cancellations):,}")
print(f"Ajustes para revision: {len(adjustments):,}")

print("\n===== TIPOS DE TRANSACCION =====")
print(df["transaction_type"].value_counts())

print("\n===== INDICADORES COMERCIALES =====")

print(
    f"Ventas brutas: GBP {sales['total_amount'].sum():,.2f}"
)

print(
    f"Pedidos: {sales['invoice_id'].nunique():,}"
)

print(
    f"Clientes identificados: "
    f"{sales['customer_id'].nunique():,}"
)

print(
    f"Productos: {sales['product_id'].nunique():,}"
)

print(
    f"Paises: {sales['country'].nunique():,}"
)

print("\n===== ARCHIVOS GENERADOS =====")
print(OUTPUT_DIR)

print("\nProceso ETL finalizado correctamente.")
