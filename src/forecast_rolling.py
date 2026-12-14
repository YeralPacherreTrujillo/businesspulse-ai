import pandas as pd

from forecast_baseline import build_baselines, load_series
from forecast_models import build_features, make_models

FOLD_DAYS = 28
FIRST_TEST_START = pd.Timestamp("2010-12-01")  # >= 1 año de historia para entrenar
MODELS = ["ridge", "hist_gb", "ensemble", "mean_4w_mismo_dia", "mismo_dia_ano_anterior"]


def wape(actual: pd.Series, pred: pd.Series) -> float:
    return (actual - pred).abs().sum() / actual.abs().sum() * 100


if __name__ == "__main__":
    series = load_series()
    X = build_features(series)
    baselines = build_baselines(series)
    end = series.index.max()

    frames = []
    start = FIRST_TEST_START
    fold = 0
    while start <= end:
        stop = min(start + pd.Timedelta(days=FOLD_DAYS - 1), end)

        # Mismos dias para todos los modelos
        test_idx = baselines.loc[start:stop].dropna().index
        if len(test_idx) >= 10:
            train_mask = (series.index < start) & series.notna().values
            X_train, y_train = X[train_mask], series[train_mask]

            out = pd.DataFrame({"actual": series.loc[test_idx]})
            for name, model in make_models().items():
                model.fit(X_train, y_train)
                out[name] = model.predict(X.loc[test_idx])
            out["ensemble"] = (out["ridge"] + out["hist_gb"]) / 2
            out["mean_4w_mismo_dia"] = baselines.loc[test_idx, "mean_4w_mismo_dia"]
            out["mismo_dia_ano_anterior"] = baselines.loc[
                test_idx, "mismo_dia_ano_anterior"
            ]
            out["fold"] = f"{start.date()}"
            frames.append(out)
            fold += 1

        start = start + pd.Timedelta(days=FOLD_DAYS)

    res = pd.concat(frames)

    print(f"Cortes evaluados: {fold} | dias evaluados: {len(res)}\n")

    # WAPE por corte
    per_fold = res.groupby("fold").apply(
        lambda g: pd.Series({m: wape(g["actual"], g[m]) for m in MODELS})
    ).round(1)
    print("=== WAPE_% por corte (inicio de cada ventana de 28 dias) ===")
    print(per_fold.to_string())

    # Cuantos cortes gana cada modelo
    wins = per_fold.idxmin(axis=1).value_counts()
    print("\n=== Cortes ganados por modelo ===")
    print(wins.to_string())

    # Metricas globales
    rows = []
    for m in MODELS:
        err = res["actual"] - res[m]
        rows.append([m, err.abs().mean(), wape(res["actual"], res[m])])
    summary = pd.DataFrame(rows, columns=["modelo", "MAE", "WAPE_%"]).round(2)
    print("\n=== Global (todos los dias evaluados) ===")
    print(summary.sort_values("WAPE_%").to_string(index=False))