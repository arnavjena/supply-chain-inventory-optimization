"""Reproduce the weekly panel from the public M5 files."""

from pathlib import Path
from urllib.request import urlretrieve
from zipfile import ZipFile
import hashlib
import duckdb
import pandas as pd
import numpy as np

URL = "https://raw.githubusercontent.com/Nixtla/m5-forecasts/main/datasets/m5.zip"
HASH = "cc704ba15d6802f8262e6ec7d4c6041e4ad6366a94365e8c84f721e450eed774"


def prepare():
    path = Path("cache/m5.zip")
    path.parent.mkdir(exist_ok=True)
    if not path.exists():
        urlretrieve(URL, path)
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != HASH:
            raise ValueError("Source changed. Check the archive version before use.")
    with ZipFile(path) as z:
        sales = []
        for chunk in pd.read_csv(z.open("sales_train_evaluation.csv"), chunksize=1500):
            sales.append(
                chunk.loc[
                    (chunk.dept_id == "HOUSEHOLD_1")
                    & chunk.store_id.isin(["CA_1", "CA_2", "CA_3"])
                ]
            )
        sales = pd.concat(sales, ignore_index=True)
        cal = pd.read_csv(z.open("calendar.csv"), parse_dates=["date"])
        cols = [f"d_{i}" for i in range(1, 1940)]
        y = sales[cols].to_numpy().reshape(len(sales), 277, 7).sum(2)
        # Restrict to established products, rank by volume in weeks 70–225 only.
        keep = (y[:, 69:225] > 0).sum(1) >= 140
        eligible = sales.loc[keep, ["store_id", "item_id"]].copy()
        eligible["volume"] = y[keep, 69:225].sum(1)
        rank = eligible.groupby("item_id").volume.agg(["size", "sum"])
        chosen = (
            rank[rank["size"] == 3].sort_values("sum", ascending=False).head(8).index
        )
        if len(chosen) != 8:
            raise ValueError(rank.to_string())
        ids = sales.index[sales.item_id.isin(chosen)]
        c = cal.iloc[:1939:7]
        panel = pd.DataFrame(
            dict(
                store_id=np.repeat(sales.loc[ids, "store_id"].values, 277),
                item_id=np.repeat(sales.loc[ids, "item_id"].values, 277),
                week=np.tile(np.arange(1, 278), len(ids)),
                units=y[ids].ravel(),
                week_start=np.tile(c.date.values, len(ids)),
                wm_yr_wk=np.tile(c.wm_yr_wk.values, len(ids)),
                events=np.tile(
                    cal.event_name_1.iloc[:1939]
                    .notna()
                    .to_numpy()
                    .reshape(-1, 7)
                    .sum(1),
                    len(ids),
                ),
            )
        )
        prices = pd.concat(
            [
                x[x.item_id.isin(chosen) & x.store_id.isin(["CA_1", "CA_2", "CA_3"])]
                for x in pd.read_csv(z.open("sell_prices.csv"), chunksize=150000)
            ]
        )
    con = duckdb.connect()
    con.register("panel", panel)
    con.register("prices", prices)
    data = con.execute(Path("app/weekly.sql").read_text()).df()
    assert (
        len(data) == 24 * 208
        and not data.duplicated(["week", "store_id", "item_id"]).any()
    )
    assert (data.units >= 0).all() and data.price_anchor.notna().all()
    data.to_csv("data/weekly_sales.csv", index=False, date_format="%Y-%m-%d")
    print(data.groupby("store_id").units.describe())
    print(data.iloc[[0, -1]].to_string())


if __name__ == "__main__":
    prepare()
