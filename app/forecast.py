"""Direct weekly forecasts. A decision at index t can see sales only up to t-1."""

import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor

FIT = 156
TEST = 182
N = 208


def load():
    df = pd.read_csv("data/weekly_sales.csv", parse_dates=["week_start"]).sort_values(
        ["week", "store_id", "item_id"]
    )
    assert len(df) == N * 24 and df.units.min() >= 0
    assert df.groupby(["store_id", "item_id"]).week.nunique().eq(N).all()
    ids = df.iloc[:24][["store_id", "item_id", "price_anchor"]].reset_index(drop=True)
    y = df.units.to_numpy().reshape(N, 24)
    dates = pd.date_range(df.week_start.min(), periods=N + 3, freq="7D")
    return ids, y, dates


def features(y, t, h):
    history = y[:t]
    recent = history[-4:].mean(axis=0)
    return pd.DataFrame(
        dict(
            store=np.arange(24) // 8,
            item=np.arange(24) % 8,
            last=history[-1],
            lag2=history[-2],
            mean4=recent,
            mean13=history[-13:].mean(axis=0),
            mean26=history[-26:].mean(axis=0),
            volatility=history[-8:].std(axis=0),
            trend=recent - history[-8:-4].mean(axis=0),
            year_ago=history[t + h - 52],
            sin=np.sin(2 * np.pi * (t + h) / 52),
            cos=np.cos(2 * np.pi * (t + h) / 52),
        )
    )


def forecasts(y):
    pred = np.zeros((N + 1, 3, 24))
    for h in range(3):
        data = pd.concat(
            [features(y, t, h) for t in range(52, N + 1)], ignore_index=True
        )
        model = LGBMRegressor(
            objective="poisson",
            n_estimators=130,
            learning_rate=0.045,
            num_leaves=15,
            min_child_samples=22,
            reg_lambda=2,
            random_state=42,
            n_jobs=2,
            verbosity=-1,
            deterministic=True,
            force_col_wise=True,
        )
        model.fit(
            data.iloc[: (FIT - h - 52) * 24],
            y[52 + h : FIT].ravel(),
            categorical_feature=["store", "item"],
        )
        pred[52:, h] = model.predict(data).reshape(-1, 24)
    return pred


def errors(y, pred):
    rows = []
    for h in range(3):
        for name, start, end in [("calibration", FIT, TEST), ("test", TEST, N)]:
            for model, forecast in [
                ("LightGBM", pred[start : end - h, h]),
                (
                    "Last 4 weeks",
                    np.array([y[t - 4 : t].mean(0) for t in range(start, end - h)]),
                ),
                ("Last year", y[start + h - 52 : end - 52]),
            ]:
                actual = y[start + h : end]
                e = forecast - actual
                rows.append(
                    dict(
                        period=name,
                        horizon=h + 1,
                        model=model,
                        observations=e.size,
                        mae=abs(e).mean(),
                        wape=abs(e).sum() / actual.sum(),
                        bias=e.sum() / actual.sum(),
                    )
                )
    return pd.DataFrame(rows)
