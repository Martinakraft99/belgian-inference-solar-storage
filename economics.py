from pathlib import Path
import pandas as pd
import numpy as np

folder = Path(__file__).parent
d = pd.read_csv(folder / "dispatch.csv")
hours = (
    pd.to_datetime(d.Brussels_time, utc=True)
    .dt.tz_convert("Europe/Brussels")
    .dt.hour.to_numpy()
)
peak = (hours >= 16) & (hours < 21)
price = np.where(peak, 150, 95)
load = d.demand_MW.to_numpy()
pv = d.PV_MW.to_numpy()
assert np.min(load - pv) > 0


def annual(years):
    return 0.07 / (1 - 1.07 ** (-years)) + 0.015


def bill(grid):
    return (grid * price).sum() / 4


def dispatch(net, size, arbitrage):
    # For each off-peak quarter charge up to the import limit.
    # Reserve enough energy to reproduce the cap-first schedule's mandatory reductions.
    headroom = np.minimum(20, np.maximum(80 - net, 0)) * 0.9 / 4
    need = np.maximum(net - 80, 0) / 4
    assert need.max() <= 5
    soc = size
    mandatory = []
    for n, c in zip(need, headroom):
        use = min(soc, n)
        mandatory.append(use)
        soc = min(size, soc - use + c)
    assert abs(size - soc) < 1e-5 or headroom[:40].sum() > size
    reserve = np.zeros(len(net) + 1)
    for i in reversed(range(len(net))):
        refill = headroom[i]
        reserve[i] = max(0, reserve[i + 1] + mandatory[i] - refill)
    assert max(reserve) <= size + 0.00001

    def simulate(soc):
        grid = net.copy()
        for i, v in enumerate(net):
            if peak[i] and arbitrage and soc < reserve[i + 1]:
                added = min(headroom[i], reserve[i + 1] - soc)
                grid[i] += 4 * added / 0.9
                soc += added
            elif peak[i] and arbitrage:
                out = min(5, v / 4, max(0, soc - reserve[i + 1]))
                soc -= out
                grid[i] -= 4 * out
            elif need[i] > 0:
                out = min(soc, need[i])
                soc -= out
                grid[i] -= 4 * out
            else:
                added = min(headroom[i], size - soc)
                soc += added
                grid[i] += 4 * added / 0.9
        return grid, soc

    _, initial = simulate(0)
    grid, end = simulate(initial)
    assert abs(initial - end) < 1e-6
    assert np.allclose(np.maximum(grid - 80, 0) / 4, need - mandatory, atol=1e-5)
    return grid


rows = []
for name, panel, size in [
    ("Grid", 0, 0),
    ("PV", 1, 0),
    ("PV + 50", 1, 50),
    ("PV + 75", 1, 75),
    ("Battery 82", 0, 82),
]:
    net = load - panel * pv
    capex = panel * 45e6 + size * 240000
    fixed = panel * 45e6 * annual(25) + size * 240000 * annual(12)
    for arb in [False, True] if size else [False]:
        grid = dispatch(net, size, arb) if size else net
        if size == 50 and not arb:
            assert np.allclose(grid, d.grid_required_MW, atol=0.0001)
        cost = bill(grid) + fixed
        rows.append(
            [
                name,
                arb,
                capex,
                bill(grid),
                fixed,
                cost,
                bill(load) - cost,
                cost / (load.sum() / 4),
                grid.max(),
                np.maximum(grid - 80, 0).sum() / 4,
            ]
        )
r = pd.DataFrame(
    rows,
    columns=[
        "system",
        "peak_price_dispatch",
        "capex_EUR",
        "purchases_EUR",
        "annualised_assets_and_OM_EUR",
        "total_EUR_per_year",
        "saving_EUR_per_year",
        "EUR_per_MWh",
        "peak_MW",
        "excess_MWh",
    ],
)
print(r.round(3).to_string(index=False))
r.to_csv(folder / "economics.csv", index=False)
print(
    "PV avoided price, cost",
    bill(pv) / (pv.sum() / 4),
    45e6 * annual(25) / (pv.sum() / 4),
)
