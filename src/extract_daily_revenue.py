from pathlib import Path

import pandas as pd
import matplotlib.pyplot as plt
from sqlalchemy import text

from database import engine

BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_FILE = BASE_DIR / "data" / "processed" / "daily_net_revenue.csv"
CHART_FILE = BASE_DIR / "reports" / "daily_net_revenue.png"

QUERY = text("""
SELECT
    d.full_date                                              AS date,
    SUM(CASE WHEN f.transaction_type = 'sale'
             THEN f.total_amount ELSE 0 END)                 AS gross_revenue,
    SUM(CASE WHEN f.transaction_type = 'cancellation'
             THEN f.total_amount ELSE 0 END)                 AS cancellation_amount,
    SUM(f.total_amount)                                      AS net_revenue,
    COUNT(DISTINCT f.invoice_id)                             AS total_orders
FROM dbo.fact_transactions f
JOIN dbo.dim_date d ON d.date_key = f.date_key
WHERE f.transaction_type IN ('sale', 'cancellation')
  AND d.full_date < (SELECT CAST(MAX(invoice_date) AS DATE)
                     FROM dbo.fact_transactions)

GROUP BY d.full_date
ORDER BY d.full_date;
""")


def extract() -> pd.DataFrame:
    with engine.connect() as conn:
        df = pd.read_sql(QUERY, conn, parse_dates=["date"])
    return df.set_index("date")


def explore(df: pd.DataFrame) -> pd.DataFrame:
    print("=== Resumen general ===")
    print(f"Dias con datos: {len(df)}")
    print(f"Rango: {df.index.min().date()} -> {df.index.max().date()}")
    print(f"Ingreso neto total: {df['net_revenue'].sum():,.2f} GBP")

    # Verificar signo de las cancelaciones (debe ser negativo)
    print(f"\nCancelaciones, total: {df['cancellation_amount'].sum():,.2f} "
          "(debe ser negativo)")

    # Calendario completo para detectar dias sin ventas
    full_range = pd.date_range(df.index.min(), df.index.max(), freq="D")
    missing = full_range.difference(df.index)
    print(f"\nDias del calendario sin registros: {len(missing)}")
    print("Por dia de semana:")
    print(pd.Series(missing.day_name()).value_counts().to_string())

    print("\n=== Estadisticas del ingreso neto diario ===")
    print(df["net_revenue"].describe().round(2).to_string())

    negatives = df[df["net_revenue"] < 0]
    print(f"\nDias con ingreso neto negativo: {len(negatives)}")

    print("\n=== Ingreso neto promedio por dia de semana ===")
    by_dow = df.groupby(df.index.day_name())["net_revenue"].mean().round(2)
    print(by_dow.sort_values(ascending=False).to_string())

    print("\n=== Ingreso neto mensual ===")
    print(df["net_revenue"].resample("MS").sum().round(2).to_string())

    return df


def plot(df: pd.DataFrame) -> None:
    CHART_FILE.parent.mkdir(exist_ok=True)
    fig, ax = plt.subplots(figsize=(14, 5))
    ax.plot(df.index, df["net_revenue"], linewidth=0.8, label="Neto diario")
    ax.plot(df.index, df["net_revenue"].rolling(7).mean(),
            linewidth=2, label="Media movil 7 dias")
    ax.set_title("Ingreso neto diario (GBP)")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(CHART_FILE, dpi=120)
    print(f"\nGrafico guardado en: {CHART_FILE}")


if __name__ == "__main__":
    data = extract()
    explore(data)

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    data.to_csv(OUTPUT_FILE)
    print(f"CSV guardado en: {OUTPUT_FILE}")

    plot(data)