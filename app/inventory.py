"""Integer case allocation under a weekly dispatch limit and store space constraints."""

from dataclasses import dataclass
import numpy as np
from ortools.graph.python import min_cost_flow
from .forecast import FIT, TEST, N

PACK = 6
STORES = np.repeat(np.arange(3), 8)


@dataclass(frozen=True)
class Assumptions:
    delay: float = 0.25
    margin: float = 0.28
    holding: float = 0.012
    inbound: float = 0.015
    space: float = 3.5
    throughput: float = 1.12


def limits(y, cfg):
    demand = y[TEST - 13 : TEST].mean(0)
    capacity = (demand.reshape(3, 8).sum(1) * cfg.space // PACK).astype(int) * PACK
    return capacity, int(demand.sum() * cfg.throughput // PACK)


def scenarios(y, pred, cfg, draws=500):
    # Draw complete 3-week residual vectors so correlations across shops are preserved.
    rng = np.random.default_rng(709)
    err = np.array([y[t : t + 3] - pred[t] for t in range(FIT, TEST - 2)])
    samples = err[rng.integers(0, len(err), draws)]
    late = rng.random((draws, 1)) < cfg.delay
    for t in range(TEST, N + 1):
        levels = np.maximum(0, pred[t] + samples)
        yield levels[:, :2].sum(1) + late * levels[:, 2]


def benefits(samples, prices, cfg):
    # Score every possible additional six units via expected shortage and excess.
    # Prefix sums avoid forming a large samples-by-stock matrix.
    grid = np.arange(int(np.ceil(samples.max())) + PACK * 2 + 1)
    benefit = []
    for column, price in zip(samples.T, prices):
        v = np.sort(column)
        j = np.searchsorted(v, grid)
        excess = (grid * j - np.r_[0.0, v.cumsum()][j]) / len(v)
        sold = grid - excess
        value = price * (sold * cfg.margin - excess * cfg.holding - grid * cfg.inbound)
        benefit.append(value[PACK:] - value[:-PACK])
    return np.array(benefit)


def allocate(position, capacity, cap, values=None, target=None):
    # One source, three store nodes, one sink. Parallel arcs represent case increments.
    room = capacity - position.reshape(3, 8).sum(1)
    if (room < 0).any():
        raise ValueError("Committed inventory exceeds space")
    flow = min_cost_flow.SimpleMinCostFlow()
    flow.add_arc_with_capacity_and_unit_cost(0, 4, int(cap), 0)
    for s, free in enumerate(room):
        flow.add_arc_with_capacity_and_unit_cost(s + 1, 4, int(free // PACK), 0)
    if values is None:
        amount = np.maximum(0, np.ceil((target - position) / PACK)).astype(int)
    else:
        amount = np.maximum(0, (values.shape[1] - position - 1) // PACK)
    # Only the first k profitable cases can be useful at each location.
    amount = np.minimum(amount, np.minimum(cap, room[STORES] // PACK))
    idx = np.repeat(np.arange(24), amount)
    if not len(idx):
        return np.zeros(24, dtype=int)
    start = position[idx] + PACK * (
        np.arange(len(idx)) - np.repeat(amount.cumsum() - amount, amount)
    )
    if values is None:
        gain = (target[idx] - start) / np.maximum(target[idx], 1)
    else:
        gain = values[idx, start]
    positive = gain > 1e-6
    chosen = idx[positive]
    if not len(chosen):
        return np.zeros(24, dtype=int)
    arcs = flow.add_arcs_with_capacity_and_unit_cost(
        np.zeros(len(chosen), dtype=int),
        STORES[chosen] + 1,
        np.ones(len(chosen), dtype=int),
        -np.maximum(1, np.rint(gain[positive] * 100000).astype(int)),
    )
    flow.set_node_supply(0, int(cap))
    flow.set_node_supply(4, -int(cap))
    if flow.solve() != flow.OPTIMAL:
        raise RuntimeError("Allocation failed")
    return (
        np.bincount(chosen, weights=flow.flows(arcs), minlength=24).astype(int) * PACK
    )


def simulate(y, pred, prices, cfg=Assumptions(), paths=100, save_plan=False):
    capacity, cap = limits(y, cfg)
    rng = np.random.default_rng(21)
    # One shipment per store per week. Both policies experience identical delays.
    delays = rng.random((N - TEST, paths, 3)) < cfg.delay
    initial = np.ceil(y[TEST - 8 : TEST].mean(0) * 1.5).astype(int)
    labels = [
        "Four-week rule",
        "Forecast only",
        "Optimized",
        "Extra buffer",
        "Simple + optimizer",
    ]
    stock = np.tile(initial, (5, paths, 1))
    due = np.zeros((5, paths, N - TEST + 3, 24), int)
    totals = np.zeros((5, paths, 3, 7))
    history = []
    smoothed = np.zeros_like(pred)
    for i in range(FIT, N + 1):
        smoothed[i] = y[i - 4 : i].mean(0)
    alternative = scenarios(y, smoothed, cfg)
    for w, samples in enumerate(scenarios(y, pred, cfg)):
        t = TEST + w
        benefits_table = benefits(samples, prices, cfg)
        alt_table = benefits(next(alternative), prices, cfg)
        stock += due[:, :, w]
        pending = due[:, :, w + 1]
        position = stock + pending
        rolling = (2 + cfg.delay) * y[t - 4 : t].mean(0)
        point = pred[t, :2].sum(0) + cfg.delay * pred[t, 2]
        orders = np.zeros_like(stock)
        for a in range(5):
            for i in range(paths):
                orders[a, i] = allocate(
                    position[a, i],
                    capacity,
                    cap,
                    values={2: benefits_table, 4: alt_table}.get(a),
                    target=[rolling, point, None, rolling + y[t - 4 : t].mean(0), None][
                        a
                    ],
                )
        assert (orders.sum(2) <= cap * PACK).all()
        assert ((position + orders).reshape(5, paths, 3, 8).sum(3) <= capacity).all()
        if t == N:
            hand = stock[:, 0].copy()
            transit = pending[:, 0].copy()
            purchase = orders[:, 0].copy()
            break
        late = delays[w][:, STORES]
        due[:, :, w + 1] += orders * (~late)
        due[:, :, w + 2] += orders * late
        lost = np.maximum(0, y[t] - stock)
        sold = y[t] - lost
        stock -= sold
        carry = stock * prices * cfg.holding
        freight = orders * prices * cfg.inbound
        net = sold * prices * cfg.margin - carry - freight
        measures = np.stack(
            [lost, lost > 0, carry, freight, net, orders, stock], axis=-1
        )
        totals += measures.reshape(5, paths, 3, 8, 7).sum(3)
        if save_plan:
            history.append((orders[:, 0].copy(), lost[:, 0].copy(), stock[:, 0].copy()))
    return (
        labels,
        totals,
        history,
        (hand, transit, purchase),
        capacity,
        cap,
        ((position * prices * (1 - cfg.margin)).sum(2)),
    )
