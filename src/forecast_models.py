import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from forecast_baseline import build_baselines, load_series, metrics


def build_features(s: pd.Series) -> pd.DataFrame:
    """Variables conocidas con al menos 7 dias de anticipacion."""
    X = pd.DataFrame(index=s.index)

    dow = pd.get_dummies(s.index.dayofweek, prefix="dow").astype(int)
    dow.index = s.index
    X = X.join(dow)

    doy = s.index.dayofyear.values
    for k in (1, 2):
        X[f"sin{k}"] = np.sin(2 * np.pi * k * doy / 365.25)
        X[f"cos{k}"] = np.cos(2 * np.pi * k * doy / 365.25)

    X["lag_7"] = s.shift(7)
    X["mean_4w"] = pd.concat(
        [s.shift(7 * k) for k in range(1, 5)], axis=1
    ).mean(axis=1)
    X["roll_28"] = s.shift(7).rolling(28, min_periods=14).mean()
    return X


def make_models() -> dict:
    return {
        "ridge": make_pipeline(
            SimpleImputer(strategy="median"),
            StandardScaler(),
            Ridge(alpha=10.0),
        ),
        "hist_gb": HistGradientBoostingRegressor(
            max_depth=3,
            learning_rate=0.05,
            max_iter=300,
            l2_regularization=1.0,
            random_state=42,
        ),
    }


if __name__ == "__main__":
    series = load_series()
    X = build_features(series)
    baselines = build_baselines(series)

    end = series.index.max()
    windows = {
        "Temporada alta (ultimas 8 semanas)": (end - pd.Timedelta(days=55), end),
        "Periodo normal (jun-jul 2011)": (pd.Timestamp("2011-06-01"),
                                          pd.Timestamp("2011-07-31")),
    }

    for name, (start, stop) in windows.items():
        # Mismos dias de evaluacion que en forecast_baseline.py
        test_idx = baselines.loc[start:stop].dropna().index
        train_mask = (series.index < start) & series.notna().values
        X_train, y_train = X[train_mask], series[train_mask]
        X_test, y_test = X.loc[test_idx], series.loc[test_idx]

        rows = []
        for model_name, model in make_models().items():
            model.fit(X_train, y_train)
            pred = pd.Series(model.predict(X_test), index=test_idx)
            rows.append([model_name, *metrics(y_test, pred)])

        # Referencias de la etapa anterior
        for ref in ("mean_4w_mismo_dia", "mismo_dia_ano_anterior"):
            rows.append([ref, *metrics(y_test, baselines.loc[test_idx, ref])])

        table = pd.DataFrame(
            rows, columns=["modelo", "MAE", "RMSE", "MAPE_%", "WAPE_%"]
        ).round(2)
        print(f"\n=== {name} | {start.date()} -> {stop.date()} "
              f"| dias evaluados: {len(test_idx)} "
              f"| filas de entrenamiento: {len(X_train)} ===")
        print(table.to_string(index=False))