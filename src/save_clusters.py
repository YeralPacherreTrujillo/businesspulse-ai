from pathlib import Path

import pandas as pd
from sqlalchemy import text

from database import engine

BASE_DIR = Path(__file__).resolve().parent.parent
CSV_FILE = BASE_DIR / "data" / "processed" / "customer_clusters.csv"
DDL_FILE = BASE_DIR / "sql" / "10_create_customer_clusters.sql"

# Nombres por posicion: 1 = mayor gasto mediano
NAMES = {
    1: "High Value",
    2: "Lapsing Mid-Value",
    3: "Recent Low-Frequency",
    4: "Lost / One-time",
}


def load_clusters() -> pd.DataFrame:
    df = pd.read_csv(CSV_FILE)
    if df["cluster"].nunique() != len(NAMES):
        raise ValueError(
            f"Se esperaban {len(NAMES)} clusters y hay {df['cluster'].nunique()}. "
            "Reejecuta cluster_customers.py con k=4."
        )
    if df["customer_id"].duplicated().any():
        raise ValueError("Hay customer_id duplicados")

    # Reordenar ids por gasto mediano descendente (estable entre corridas)
    order = (df.groupby("cluster")["monetary"].median()
               .sort_values(ascending=False).index)
    rank = {old: new for new, old in enumerate(order, start=1)}
    df["cluster_id"] = df["cluster"].map(rank)
    df["cluster_name"] = df["cluster_id"].map(NAMES)

    print("=== Verifica que cada nombre corresponde al perfil ===")
    check = df.groupby(["cluster_id", "cluster_name"]).agg(
        clientes=("customer_id", "count"),
        recency_med=("recency", "median"),
        frequency_med=("frequency", "median"),
        monetary_med=("monetary", "median"),
    ).round(1)
    print(check.to_string(), "\n")

    return pd.DataFrame({
        "customer_id": df["customer_id"].astype(int),
        "cluster_id": df["cluster_id"].astype(int),
        "cluster_name": df["cluster_name"],
        "rfm_segment": df["customer_segment"],
    })


if __name__ == "__main__":
    data = load_clusters()

    # Una transaccion; el cluster se recalcula completo en cada corrida
    with engine.begin() as conn:
        conn.exec_driver_sql(DDL_FILE.read_text(encoding="utf-8"))
        deleted = conn.execute(text("DELETE FROM dbo.customer_clusters")).rowcount
        data.to_sql("customer_clusters", conn, schema="dbo",
                    if_exists="append", index=False)
        total = conn.execute(
            text("SELECT COUNT(*) FROM dbo.customer_clusters")
        ).scalar()

    print(f"Filas reemplazadas: {deleted}")
    print(f"Filas insertadas: {len(data)}")
    print(f"Total en dbo.customer_clusters: {total}")