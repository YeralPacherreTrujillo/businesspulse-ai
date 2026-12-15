from pathlib import Path

import pandas as pd
from sqlalchemy import text

from database import engine

BASE_DIR = Path(__file__).resolve().parent.parent
CSV_FILE = BASE_DIR / "data" / "processed" / "sales_anomalies.csv"
DDL_FILE = BASE_DIR / "sql" / "09_create_sales_anomalies.sql"

REQUIRED = ["date", "actual", "expected", "ratio", "robust_z", "type",
            "is_anomaly", "total_orders", "cancel_pct", "avg_order_value"]
NOT_NULL = ["actual", "expected", "ratio", "type", "is_anomaly", "total_orders"]


def load_anomalies() -> pd.DataFrame:
    df = pd.read_csv(CSV_FILE, parse_dates=["date"])
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise ValueError(f"Faltan columnas en el CSV: {missing}")
    if df["date"].duplicated().any():
        raise ValueError("Hay fechas duplicadas en el CSV")
    if df[NOT_NULL].isna().any().any():
        raise ValueError("Hay nulos en columnas obligatorias")

    return pd.DataFrame({
        "anomaly_date": df["date"].dt.date,
        "actual_revenue": df["actual"].round(2),
        "expected_revenue": df["expected"].round(2),
        "ratio": df["ratio"].round(4),
        "robust_z": df["robust_z"].round(4),
        "anomaly_type": df["type"],
        "is_anomaly": df["is_anomaly"].astype(bool),
        "total_orders": df["total_orders"].astype(int),
        "cancel_pct": df["cancel_pct"].round(2),
        "avg_order_value": df["avg_order_value"].round(2),
    })


if __name__ == "__main__":
    data = load_anomalies()

    # Una sola transaccion. El puntaje se recalcula completo en cada corrida,
    # asi que se reemplaza toda la tabla.
    with engine.begin() as conn:
        conn.exec_driver_sql(DDL_FILE.read_text(encoding="utf-8"))
        deleted = conn.execute(text("DELETE FROM dbo.sales_anomalies")).rowcount
        data.to_sql("sales_anomalies", conn, schema="dbo",
                    if_exists="append", index=False)
        total = conn.execute(
            text("SELECT COUNT(*) FROM dbo.sales_anomalies")
        ).scalar()
        flagged = conn.execute(
            text("SELECT COUNT(*) FROM dbo.sales_anomalies WHERE is_anomaly = 1")
        ).scalar()

    print(f"Filas reemplazadas: {deleted}")
    print(f"Filas insertadas: {len(data)}")
    print(f"Total en dbo.sales_anomalies: {total} | marcadas: {flagged}")