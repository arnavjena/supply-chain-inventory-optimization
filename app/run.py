from .forecast import load, forecasts, errors, TEST, N
from .inventory import simulate, Assumptions, PACK
from pathlib import Path
import pandas as pd
import numpy as np


def run():
    ids, y, dates = load()
    p = forecasts(y)
    root = Path("reports")
    root.mkdir(exist_ok=True)
    errors(y, p).to_csv(root / "forecast_errors.csv", index=False)
    plans = []
    metrics = []
    comparisons = []
    for title, cfg in [
        ("Base", Assumptions()),
        ("More delays", Assumptions(delay=0.50)),
        ("Tight storage", Assumptions(space=2.8)),
        ("High holding cost", Assumptions(holding=0.04)),
        ("Supply squeeze", Assumptions(throughput=0.8)),
    ]:
        labels, totals, history, example, capacity, cap, terminal = simulate(
            y, p, ids.price_anchor.to_numpy(), cfg, paths=100, save_plan=title == "Base"
        )
        for a, label in enumerate(labels):
            for i, store in enumerate(["CA_1", "CA_2", "CA_3", "All"]):
                rows = totals[a, :, i] if i < 3 else totals[a].sum(1)
                demand = y[TEST:, 8 * i : 8 * i + 8].sum() if i < 3 else y[TEST:].sum()
                lost, outs, carry, inbound, net, ordered, held = rows.mean(0)
                metrics.append(
                    dict(
                        scenario=title,
                        policy=label,
                        store=store,
                        demand=demand,
                        units_short=lost,
                        fill_pct=100 * (1 - lost / demand),
                        stockout_pct=100 * outs / (208 if i < 3 else 624),
                        storage_usd=carry,
                        delivery_usd=inbound,
                        net_usd=net,
                        ordered=ordered,
                        average_on_hand=held / 26,
                    )
                )
            profits = totals[a, :, :, 4].sum(1)
            delta = profits - totals[0, :, :, 4].sum(1)
            comparisons.append(
                dict(
                    scenario=title,
                    policy=label,
                    mean_gain=delta.mean(),
                    p05=np.percentile(delta, 5),
                    p95=np.percentile(delta, 95),
                    paths_ahead=int((delta > 0).sum()),
                    closing_value=terminal[a].mean(),
                    net_with_10pct_write_down=(profits - terminal[a] * 0.1).mean(),
                )
            )
        for j, policy in enumerate(labels):
            hand, pending, order = [x[j] for x in example]
            table = ids.copy()
            table["scenario"] = title
            table["policy"] = policy
            table["review_date"] = str(dates[N].date())
            table["on_hand"] = hand
            table["already_ordered"] = pending
            table["forecast_1w"] = p[N, 0].round(1)
            table["forecast_3w"] = p[N].sum(0).round(1)
            table["buy_cases"] = order // PACK
            table["buy_units"] = order
            table["purchase_usd"] = (
                order * table.price_anchor * (1 - cfg.margin)
            ).round(2)
            table["store_capacity"] = np.repeat(capacity, 8)
            table["network_case_limit"] = cap
            plans.append(table)
            if policy == "Optimized" and title == "Base":
                table.to_csv(root / "purchase_plan.csv", index=False)
        if title == "Base":
            replay = []
            for w, (ordered, lost, end) in enumerate(history):
                for a, label in enumerate(labels):
                    z = ids.copy()
                    z["week_start"] = dates[TEST + w]
                    z["policy"] = label
                    z["actual_units"] = y[TEST + w]
                    z["forecast_1w"] = p[TEST + w, 0].round(3)
                    z["order_units"] = ordered[a]
                    z["short_units"] = lost[a]
                    z["end_units"] = end[a]
                    replay.append(z)
            pd.concat(replay).to_csv(root / "example_path.csv", index=False)
        print(title, flush=True)
    pd.concat(plans).to_csv(root / "all_plans.csv", index=False)
    pd.DataFrame(metrics).round(5).to_csv(root / "policy_results.csv", index=False)
    pd.DataFrame(comparisons).round(5).to_csv(root / "paired_results.csv", index=False)


if __name__ == "__main__":
    run()
