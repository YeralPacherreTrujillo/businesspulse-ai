import math

import numpy as np
import pandas as pd

from forecast_baseline import load_series
from forecast_models import make_models

FOLD_DAYS = 28
FIRST_TEST_START = pd.Timestamp("2010-12-01")
HORIZONS = [7, 14, 28]


def build_features_h(s: pd.Series, h: int) -> pd.DataFrame:
    """Variables usando solo datos con al menos h dias de antiguedad."""
    base = math.ceil(h / 7) * 7  # multiplo de 7: conserva el mismo dia de semana
    X = pd.DataFrame(index=s.index)

    dow = pd.get_dummies(s.index.day_of_week, prefix="dow").astype(int)
    dow.index = s.index
    X = X.join(dow)

    doy = s.index.day_of_year.values
    for k in (1, 2):
        X[f"sin{k}"] = np.sin(2 * np.pi * k * doy / 365.25)
        X[f"cos{k}"] = np.cos(2 * np.pi * k * doy / 365.25)

    X["lag"] = s.shift(base)
    X["mean_4w"] = pd.concat(
        [s.shift(base + 7 * k) for k in range(4)], axis=1
    ).mean(axis=1)
    X["roll_28"] = s.shift(base).rolling(28, min_periods=14).mean()
    return X


def wape(actual, pred) -> float:
    return (actual - pred).abs().sum() / actual.abs().sum() * 100


if __name__ == "__main__":
    series = load_series()
    end = series.index.max()
    rows = []

    for h in HORIZONS:
        X = build_features_h(series, h)
        base_col = X["mean_4w"]  # baseline: promedio de 4 semanas, mismo dia

        frames = []
        start = FIRST_TEST_START
        while start <= end:
            stop = min(start + pd.Timedelta(days=FOLD_DAYS - 1), end)
            window = series.loc[start:stop]
            test_idx = window.dropna().index.intersection(
                base_col.dropna().index
            )
            if len(test_idx) >= 10:
                train_mask = (series.index < start) & series.notna().values
                out = pd.DataFrame({"actual": series.loc[test_idx]})
                for name, model in make_models().items():
                    model.fit(X[train_mask], series[train_mask])
                    out[name] = model.predict(X.loc[test_idx])
                out["ensemble"] = (out["ridge"] + out["hist_gb"]) / 2
                out["baseline"] = base_col.loc[test_idx]
                frames.append(out)
            start += pd.Timedelta(days=FOLD_DAYS)

        res = pd.concat(frames)
        for m in ("ensemble", "ridge", "hist_gb", "baseline"):
            rows.append([
                h, m, len(res),
                (res["actual"] - res[m]).abs().mean(),
                wape(res["actual"], res[m]),
            ])

    table = pd.DataFrame(
        rows, columns=["horizonte_dias", "modelo", "dias_eval", "MAE", "WAPE_%"]
    ).round(2)
    print(table.to_string(index=False))