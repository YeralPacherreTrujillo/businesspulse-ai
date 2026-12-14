
from pathlib import Path
import hashlib
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent

SOURCE = BASE_DIR / "data" / "processed" / "transactions.csv"
OUTPUT = BASE_DIR / "data" / "processed" / "transactions_test.csv"

df = pd.read_csv(
    SOURCE,
    dtype={"customer_id": "Int64"},
    parse_dates=["invoice_date"]
)

# Copiar una transaccion existente
new_row = df.iloc[0].copy()

# Asignar un identificador exclusivo para la prueba
new_row["invoice_id"] = "TEST_INCREMENTAL_20261213"

# Calcular nuevamente su hash
customer = (
    str(int(new_row["customer_id"]))
    if pd.notna(new_row["customer_id"])
    else "UNKNOWN"
)

values = [
    str(new_row["invoice_id"]).strip(),
    str(new_row["product_id"]).strip().upper(),
    str(new_row["product_name"]).strip().upper(),
    new_row["invoice_date"].isoformat(timespec="seconds"),
    str(int(new_row["quantity"])),
    f"{float(new_row['unit_price']):.4f}",
    customer,
    str(new_row["country"]).strip(),
    str(new_row["transaction_type"])
]

new_row["source_row_hash"] = hashlib.sha256(
    "|".join(values).encode("utf-8")
).hexdigest()

# Agregar la transaccion de prueba
test_df = pd.concat(
    [df, pd.DataFrame([new_row])],
    ignore_index=True
)

test_df.to_csv(OUTPUT, index=False)

print("Archivo de prueba creado correctamente.")
print(f"Registros: {len(test_df):,}")
print(f"Hash de prueba: {new_row['source_row_hash']}")
print(OUTPUT)
