from pathlib import Path

import pandas as pd
from sqlalchemy import text

from database import engine

BASE_DIR = Path(__file__).resolve().parent.parent
CSV_FILE = BASE_DIR / "data" / "processed" / "sales_forecast.csv"
DDL_FILE = BASE_DIR / "sql" / "07_create_sales_forecast.sql"

REQUIRED = ["date", "forecast", "lower_80", "upper_80",
            "model", "horizon_days", "generated_on"]


def load_forecast() -> pd.DataFrame:
    df = pd.read_csv(CSV_FILE, parse_dates=["date", "generated_on"])
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise ValueError(f"Faltan columnas en el CSV: {missing}")
    if df.isna().any().any():
        raise ValueError("El CSV de pronostico tiene valores nulos")
    if (df["lower_80"] > df["forecast"]).any() or (df["forecast"] > df["upper_80"]).any():
        raise ValueError("Hay filas con forecast fuera de su rango 80%")

    out = pd.DataFrame({
        "forecast_date": df["date"].dt.date,
        "forecast_value": df["forecast"].round(2),
        "lower_80": df["lower_80"].round(2),
        "upper_80": df["upper_80"].round(2),
        "model": df["model"],
        "horizon_days": df["horizon_days"],
        "generated_on": df["generated_on"].dt.date,
    })
    return out


if __name__ == "__main__":
    data = load_forecast()
    model = data["model"].iloc[0]
    generated_on = data["generated_on"].iloc[0]

    # Una sola transaccion: si algo falla, no queda nada a medias
    with engine.begin() as conn:
        conn.exec_driver_sql(DDL_FILE.read_text(encoding="utf-8"))

        # Idempotente: reemplaza solo la corrida del mismo modelo y dia
        deleted = conn.execute(
            text("DELETE FROM dbo.sales_forecast "
                 "WHERE model = :m AND generated_on = :g"),
            {"m": model, "g": generated_on},
        ).rowcount

        data.to_sql("sales_forecast", conn, schema="dbo",
                    if_exists="append", index=False)

        total = conn.execute(
            text("SELECT COUNT(*) FROM dbo.sales_forecast")
        ).scalar()

    print(f"Filas reemplazadas de esta corrida: {deleted}")
    print(f"Filas insertadas: {len(data)}")
    print(f"Total en dbo.sales_forecast: {total}")