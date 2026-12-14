from pathlib import Path

import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_FILE = BASE_DIR / "data" / "processed" / "daily_net_revenue.csv"


# Ultimo dia con datos completos. El 2011-12-09 solo llega hasta las 12:50.
# Quitar o actualizar este limite cuando el ETL incremental cargue datos nuevos.
LAST_COMPLETE_DAY = pd.Timestamp("2011-12-08")


def load_series() -> pd.Series:
    df = pd.read_csv(DATA_FILE, parse_dates=["date"], index_col="date")
    df = df.loc[:LAST_COMPLETE_DAY]
    full_range = pd.date_range(df.index.min(), df.index.max(), freq="D")
    # Dias sin registro quedan como NaN (negocio cerrado)
    return df["net_revenue"].reindex(full_range)


def build_baselines(s: pd.Series) -> pd.DataFrame:
    preds = pd.DataFrame({"actual": s})
    # 1. Mismo dia de la semana pasada
    preds["naive_7d"] = s.shift(7)
    # 2. Promedio del mismo dia de la semana en las ultimas 4 semanas
    preds["mean_4w_mismo_dia"] = pd.concat(
        [s.shift(7 * k) for k in range(1, 5)], axis=1
    ).mean(axis=1)
    # 3. Mismo dia (misma posicion semanal) del año anterior
    preds["mismo_dia_ano_anterior"] = s.shift(364)
    return preds


def metrics(actual: pd.Series, pred: pd.Series) -> list:
    err = actual - pred
    mae = err.abs().mean()
    rmse = np.sqrt((err ** 2).mean())
    pos = actual > 0  # MAPE solo donde el real es positivo
    mape = (err[pos].abs() / actual[pos]).mean() * 100
    wape = err.abs().sum() / actual.abs().sum() * 100
    return [mae, rmse, mape, wape]


if __name__ == "__main__":
    series = load_series()
    preds = build_baselines(series)

    end = series.index.max()
    windows = {
        "Temporada alta (ultimas 8 semanas)": (end - pd.Timedelta(days=55), end),
        "Periodo normal (jun-jul 2011)": (pd.Timestamp("2011-06-01"),
                                          pd.Timestamp("2011-07-31")),
    }

    for name, (start, stop) in windows.items():
        # Mismos dias para todos los modelos: solo dias con real y con prediccion
        chunk = preds.loc[start:stop].dropna()
        rows = [
            [col, *metrics(chunk["actual"], chunk[col])]
            for col in preds.columns.drop("actual")
        ]
        table = pd.DataFrame(
            rows, columns=["modelo", "MAE", "RMSE", "MAPE_%", "WAPE_%"]
        ).round(2)
        print(f"\n=== {name} | {start.date()} -> {stop.date()} "
              f"| dias evaluados: {len(chunk)} ===")
        print(table.to_string(index=False))