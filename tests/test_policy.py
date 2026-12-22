from pathlib import Path
import json
import numpy as np
import pandas as pd
import pytest
from app.forecast import load, features, TEST, forecasts, errors
from app.inventory import PACK, allocate, Assumptions, benefits, limits, simulate


@pytest.fixture(scope="module")
def context():
    ids, y, dates = load()
    return ids, y, dates, forecasts(y)


def test_source(context):
    ids, y, dates, p = context
    assert len(ids) == 24 and ids.item_id.nunique() == 8
    assert y[TEST:].sum() == 37736
    assert str(dates[TEST].date()) == "2015-11-21"
    assert str(dates[-3].date()) == "2016-05-21"


def test_causal_features(context):
    _, y, _, _ = context
    altered = y.copy()
    altered[TEST:] += 300
    for h in range(3):
        pd.testing.assert_frame_equal(features(y, TEST, h), features(altered, TEST, h))


def test_forecast_window(context):
    _, y, _, p = context
    assert np.isfinite(p).all() and (p[TEST:] > 0).all()
    table = errors(y, p)
    assert table.query(
        "period=='test' and model=='LightGBM'"
    ).observations.to_list() == [624, 600, 576]
    assert table.query(
        "period=='test' and model=='Last 4 weeks' and horizon==1"
    ).wape.iloc[0] == pytest.approx(0.222493, abs=0.00001)


def test_capacity(context):
    _, y, _, _ = context
    cap, limit = limits(y, Assumptions())
    assert limit == 340
    with pytest.raises(ValueError):
        allocate(np.full(24, 10000), cap, limit, target=np.full(24, 20000))


def test_priority_and_case_size():
    values = np.zeros((24, 31))
    values[0, :6] = 2
    values[1, :6] = 4
    values[9, :6] = 3
    orders = allocate(np.zeros(24, int), np.array([6, 6, 6]), 2, values=values)
    assert orders.sum() == 12 and orders[1] == orders[9] == 6


def test_unused_capacity():
    orders = allocate(np.zeros(24, int), np.full(3, 600), 20, values=-np.ones((24, 31)))
    assert not orders.any()


def test_marginal_values():
    table = benefits(np.array([[10] * 24, [20] * 24]), np.ones(24), Assumptions())
    assert (np.diff(table, axis=1) < 1e-9).all()
    assert table[0, 0] > 0 and table[0, -1] < 0


def test_replay(context):
    ids, y, dates, p = context
    names, results, hist, plan, capacity, limit, _ = simulate(
        y, p, ids.price_anchor.to_numpy(), paths=3, save_plan=True
    )
    assert len(hist) == 26
    for ordered, lost, end in hist:
        assert (ordered % PACK == 0).all() and (ordered.sum(1) <= limit * PACK).all()
        assert (lost >= 0).all() and (end >= 0).all()
    assert (sum(x[1] for x in hist).sum(1) == results[:, 0, :, 0].sum(1)).all()
    assert ((plan[0] + plan[1] + plan[2]).reshape(5, 3, 8).sum(2) <= capacity).all()


def test_all_purchases():
    d = pd.read_csv("reports/all_plans.csv")
    assert len(d) == 600
    assert (d.buy_cases * 6 == d.buy_units).all()
    for _, g in d.groupby(["scenario", "policy"]):
        assert g.buy_cases.sum() <= g.network_case_limit.iloc[0]
        for _, s in g.groupby("store_id"):
            assert (
                s.on_hand + s.already_ordered + s.buy_units
            ).sum() <= s.store_capacity.iloc[0]


def test_financials():
    d = pd.read_csv("reports/policy_results.csv")
    assert len(d) == 100
    for _, g in d.groupby(["scenario", "policy"]):
        assert (
            abs(g[g.store != "All"].net_usd.sum() - g[g.store == "All"].net_usd.iloc[0])
            < 0.0001
        )
    z = pd.read_csv("reports/example_path.csv")
    assert (z.actual_units >= z.short_units).all()
    assert z.groupby("policy").actual_units.sum().eq(37736).all()


def test_plan_in_demo():
    d = pd.read_csv("reports/purchase_plan.csv")
    assert d.buy_cases.sum() == 207 and d.purchase_usd.sum() == pytest.approx(873.07)
    html = Path("docs/index.html").read_text(encoding="utf-8")
    assert "__TABLES__" not in html and "weekly_sales.csv" in html


def test_powerbi_bindings():
    root = Path("powerbi")
    model = json.loads((root / "Stock.SemanticModel/model.bim").read_text())
    tables = {t["name"]: t for t in model["model"]["tables"]}
    visuals = list(root.rglob("visual.json"))
    assert len(visuals) == 6
    for path in visuals:
        roles = json.loads(path.read_text())["visual"]["query"]["queryState"]
        for data in roles.values():
            for col in data["projections"]:
                kind, expr = next(iter(col["field"].items()))
                table = tables[expr["Expression"]["SourceRef"]["Entity"]]
                assert expr["Property"] in [
                    x["name"] for x in table[kind.lower() + "s"]
                ]
