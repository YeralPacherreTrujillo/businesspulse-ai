from datetime import date
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from forecast_baseline import load_series
from forecast_horizon import FIRST_TEST_START, FOLD_DAYS, build_features_h
from forecast_models import make_models

HORIZON = 28
BASE_DIR = Path(__file__).resolve().parent.parent
OUT_CSV = BASE_DIR / "data" / "processed" / "sales_forecast.csv"
OUT_PNG = BASE_DIR / "reports" / "sales_forecast.png"


def fit_predict(X_train, y_train, X_pred) -> np.ndarray:
    """Ensamble: promedio de ridge y hist_gb."""
    preds = []
    for model in make_models().values():
        model.fit(X_train, y_train)
        preds.append(model.predict(X_pred))
    return np.mean(preds, axis=0)


def residual_ratios(ext: pd.Series, X: pd.DataFrame, last: pd.Timestamp) -> np.ndarray:
    """Cocientes real/predicho de la validacion rolling (horizonte 28)."""
    ratios = []
    start = FIRST_TEST_START
    valid_idx = X.dropna(subset=["mean_4w"]).index
    while start <= last:
        stop = min(start + pd.Timedelta(days=FOLD_DAYS - 1), last)
        test_idx = ext.loc[start:stop].dropna().index.intersection(valid_idx)
        if len(test_idx) >= 10:
            train_mask = (ext.index < start) & ext.notna().values
            pred = fit_predict(X[train_mask], ext[train_mask], X.loc[test_idx])
            actual = ext.loc[test_idx].values
            ok = (pred > 0) & (actual > 0)
            ratios.append(actual[ok] / pred[ok])
        start += pd.Timedelta(days=FOLD_DAYS)
    return np.concatenate(ratios)


def plot(series: pd.Series, fc: pd.DataFrame) -> None:
    OUT_PNG.parent.mkdir(exist_ok=True)
    recent = series.dropna().iloc[-90:]
    fig, ax = plt.subplots(figsize=(14, 5))
    ax.plot(recent.index, recent.values, linewidth=1, label="Real (ultimos 90 dias)")
    ax.plot(fc.index, fc["forecast"], marker="o", markersize=3,
            linewidth=1.5, label="Pronostico")
    ax.fill_between(fc.index, fc["lower_80"], fc["upper_80"],
                    alpha=0.25, label="Rango 80%")
    ax.set_title("Pronostico de ingreso neto diario - proximos 28 dias (GBP)")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT_PNG, dpi=120)
    print(f"Grafico guardado en: {OUT_PNG}")


if __name__ == "__main__":
    series = load_series()
    last = series.index.max()
    future_idx = pd.date_range(last + pd.Timedelta(days=1), periods=HORIZON, freq="D")

    # Serie extendida con NaN en el futuro: las variables usan lags >= 28 dias
    ext = series.reindex(series.index.append(future_idx))
    X = build_features_h(ext, HORIZON)

    # Banda de incertidumbre a partir de la validacion
    ratios = residual_ratios(ext, X, last)
    q10, q50, q90 = np.quantile(ratios, [0.10, 0.50, 0.90])
    print(f"Cocientes real/predicho (validacion, n={len(ratios)}): "
          f"p10={q10:.2f} | mediana={q50:.2f} | p90={q90:.2f}")

    # Entrenar con todo el historico y pronosticar
    train_mask = ext.notna().values
    pred = fit_predict(X[train_mask], ext[train_mask], X.loc[future_idx])

    fc = pd.DataFrame({"forecast": pred}, index=future_idx)
    fc["lower_80"] = fc["forecast"] * q10
    fc["upper_80"] = fc["forecast"] * q90

    # Dias probablemente cerrados: ese dia de la semana, un año antes, sin registros
    year_ago = ext.reindex(future_idx - pd.Timedelta(days=364))
    fc["closed"] = year_ago.isna().values

    closed = fc[fc["closed"]]
    print(f"\nDias excluidos por probable cierre ({len(closed)}):")
    print(", ".join(f"{d:%a %Y-%m-%d}" for d in closed.index))

    open_days = fc[~fc["closed"]].drop(columns="closed").round(2)
    print(f"\n=== Pronostico: dias operativos ({len(open_days)}) ===")
    print(open_days.to_string())

    weekly = open_days["forecast"].resample("W-SUN").sum().round(0)
    print("\n=== Total pronosticado por semana (lun-dom) ===")
    print(weekly.to_string())
    print(f"\nTotal 28 dias: {open_days['forecast'].sum():,.0f} GBP "
          f"(rango 80% por dia, no sumable directamente)")

    out = open_days.reset_index().rename(columns={"index": "date"})
    out["model"] = "ensemble_ridge_histgb"
    out["horizon_days"] = HORIZON
    out["generated_on"] = date.today().isoformat()
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT_CSV, index=False)
    print(f"\nCSV guardado en: {OUT_CSV}")

    plot(series, open_days)