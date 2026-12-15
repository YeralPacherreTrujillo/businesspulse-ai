import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler
from sqlalchemy import text

from database import engine

BASE_DIR = Path(__file__).resolve().parent.parent
OUT_CSV = BASE_DIR / "data" / "processed" / "customer_clusters.csv"
OUT_PNG = BASE_DIR / "reports" / "customer_clusters.png"

K_RANGE = range(2, 11)
K_AUTO_RANGE = range(3, 9)

QUERY = text("""
SELECT customer_id, customer_segment, recency, frequency, monetary
FROM dbo.customer_rfm
""")


def load_data() -> pd.DataFrame:
    with engine.connect() as conn:
        return pd.read_sql(QUERY, conn)


def prepare(df: pd.DataFrame) -> tuple[pd.DataFrame, np.ndarray]:
    bad = (df["monetary"] <= 0) | (df["frequency"] <= 0)
    print(f"Clientes con monetary o frequency <= 0: {int(bad.sum())}")
    df = df[~bad].copy()

    feats = np.log1p(df[["recency", "frequency", "monetary"]])
    return df, StandardScaler().fit_transform(feats)


def evaluate_k(X: np.ndarray) -> pd.DataFrame:
    rows = []
    for k in K_RANGE:
        km = KMeans(n_clusters=k, n_init=10, random_state=42).fit(X)
        rows.append([k, silhouette_score(X, km.labels_), km.inertia_])
    return pd.DataFrame(rows, columns=["k", "silhouette", "inertia"]).round(3)


def plot(X: np.ndarray, labels: np.ndarray, k: int) -> None:
    OUT_PNG.parent.mkdir(exist_ok=True)
    pca = PCA(n_components=2, random_state=42)
    pts = pca.fit_transform(X)
    fig, ax = plt.subplots(figsize=(9, 6))
    sc = ax.scatter(pts[:, 0], pts[:, 1], c=labels, cmap="tab10", s=8, alpha=0.7)
    ax.legend(*sc.legend_elements(), title="Cluster")
    var = pca.explained_variance_ratio_.sum() * 100
    ax.set_title(f"Clusters K-Means (k={k}) - PCA 2D, {var:.0f}% de la varianza")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT_PNG, dpi=120)
    print(f"Grafico guardado en: {OUT_PNG}")


if __name__ == "__main__":
    df, X = prepare(load_data())
    print(f"Clientes analizados: {len(df)}\n")

    metrics = evaluate_k(X)
    print("=== Silueta e inercia por k ===")
    print(metrics.to_string(index=False))

    if len(sys.argv) > 1:
        k = int(sys.argv[1])
        print(f"\nk forzado por argumento: {k}")
    else:
        auto = metrics[metrics["k"].isin(K_AUTO_RANGE)]
        k = int(auto.loc[auto["silhouette"].idxmax(), "k"])
        print(f"\nk elegido (mejor silueta entre 3 y 8): {k}")

    km = KMeans(n_clusters=k, n_init=10, random_state=42).fit(X)
    df["cluster"] = km.labels_

    profile = df.groupby("cluster").agg(
        clientes=("customer_id", "count"),
        recency_med=("recency", "median"),
        frequency_med=("frequency", "median"),
        monetary_med=("monetary", "median"),
        monetary_total=("monetary", "sum"),
    ).round(1)
    profile["pct_clientes"] = (profile["clientes"] / len(df) * 100).round(1)
    profile["pct_ingresos"] = (
        profile["monetary_total"] / profile["monetary_total"].sum() * 100
    ).round(1)
    print("\n=== Perfil de cada cluster (medianas) ===")
    print(profile.to_string())

    print("\n=== Cluster vs segmento RFM (numero de clientes) ===")
    print(pd.crosstab(df["customer_segment"], df["cluster"]).to_string())

    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT_CSV, index=False)
    print(f"\nCSV guardado en: {OUT_CSV}")

    plot(X, km.labels_, k)