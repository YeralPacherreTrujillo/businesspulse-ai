from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from forecast_baseline import DATA_FILE, load_series
from forecast_final import fit_predict
from forecast_horizon import FIRST_TEST_START, FOLD_DAYS, build_features_h

HORIZON = 28
Z_THRESHOLD = 3.0

BASE_DIR = Path(__file__).resolve().parent.parent
OUT_CSV = BASE_DIR / "data" / "processed" / "sales_anomalies.csv"
OUT_PNG = BASE_DIR / "reports" / "sales_anomalies.png"


def expected_revenue(series: pd.Series) -> pd.DataFrame:
    """Esperado fuera de muestra: rolling de 28 dias, solo con datos previos."""
    X = build_features_h(series, HORIZON)
    last = series.index.max()
    parts = []
    start = FIRST_TEST_START
    while start <= last:
        stop = min(start + pd.Timedelta(days=FOLD_DAYS - 1), last)
        test_idx = series.loc[start:stop].dropna().index
        if len(test_idx) > 0:
            train_mask = (series.index < start) & series.notna().values
            pred = fit_predict(X[train_mask], series[train_mask], X.loc[test_idx])
            parts.append(pd.DataFrame(
                {"actual": series.loc[test_idx], "expected": pred}, index=test_idx
            ))
        start += pd.Timedelta(days=FOLD_DAYS)
    return pd.concat(parts)


def score(df: pd.DataFrame) -> tuple[pd.DataFrame, float, float]:
    df = df.copy()
    df["expected"] = df["expected"].clip(lower=1.0)
    positive = df["actual"] > 0

    df["ratio"] = df["actual"] / df["expected"]
    df["log_ratio"] = np.where(
        positive, np.log(df["actual"].clip(lower=1.0) / df["expected"]), np.nan
    )

    med = df["log_ratio"].median()
    scale = 1.4826 * (df["log_ratio"] - med).abs().median()
    df["robust_z"] = (df["log_ratio"] - med) / scale

    df["type"] = np.select(
        [~positive, df["robust_z"] > Z_THRESHOLD, df["robust_z"] < -Z_THRESHOLD],
        ["negative_net", "spike", "drop"],
        default="normal",
    )
    df["is_anomaly"] = df["type"] != "normal"
    return df, med, scale


def add_context(df: pd.DataFrame) -> pd.DataFrame:
    ctx = pd.read_csv(DATA_FILE, parse_dates=["date"], index_col="date")
    df = df.join(ctx[["gross_revenue", "cancellation_amount", "total_orders"]])
    df["cancel_pct"] = (-df["cancellation_amount"] / df["gross_revenue"] * 100)
    df["avg_order_value"] = df["gross_revenue"] / df["total_orders"]
    return df


def plot(df: pd.DataFrame) -> None:
    OUT_PNG.parent.mkdir(exist_ok=True)
    fig, ax = plt.subplots(figsize=(14, 5))
    ax.plot(df.index, df["actual"], linewidth=0.8, label="Ingreso neto real")
    ax.plot(df.index, df["expected"], linewidth=1, alpha=0.7, label="Esperado (modelo)")
    for kind, color in (("spike", "tab:green"), ("drop", "tab:red"),
                        ("negative_net", "black")):
        pts = df[df["type"] == kind]
        ax.scatter(pts.index, pts["actual"], color=color, zorder=3,
                   label=f"{kind} ({len(pts)})")
    ax.set_title("Anomalias en ingreso neto diario (GBP)")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT_PNG, dpi=120)
    print(f"Grafico guardado en: {OUT_PNG}")


if __name__ == "__main__":
    series = load_series()
    scored, med, scale = score(expected_revenue(series))
    scored = add_context(scored)

    print(f"Dias evaluados: {len(scored)} "
          f"({scored.index.min().date()} -> {scored.index.max().date()})")
    print(f"Sesgo tipico real/esperado: {np.exp(med):.2f} | "
          f"escala robusta (log): {scale:.3f} | umbral |z| > {Z_THRESHOLD}")

    print("\n=== Resumen por tipo ===")
    print(scored["type"].value_counts().to_string())

    flagged = scored[scored["is_anomaly"]].copy()
    cols = ["actual", "expected", "ratio", "robust_z", "type",
            "total_orders", "cancel_pct", "avg_order_value"]
    print(f"\n=== Dias marcados ({len(flagged)}) ===")
    print(flagged[cols].round(2).to_string())

    out = scored.reset_index().rename(columns={"index": "date"})
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT_CSV, index=False)
    print(f"\nCSV guardado en: {OUT_CSV}")

    plot(scored)