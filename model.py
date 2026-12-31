"""Run with Python 3, pandas and numpy. Input files are beside the script."""
from pathlib import Path
import numpy as np
import pandas as pd

folder = Path(__file__).resolve().parent
solar = pd.read_csv(folder / "solar.csv", index_col=0)
t = pd.to_datetime(solar.index, utc=True).tz_convert("Europe/Brussels")
assert len(t) == 35040 and t.is_unique and (np.diff(t.asi8) == 900000000000).all()
pv = (60 * solar.measured / solar.monitoredcapacity).to_numpy()
assert np.isfinite(pv).all() and pv.min() >= 0
annual_MWh = 629953.24


def profile(code_share=0.5, shift=0, field="generated", floor=None, local=False):
    mix = np.zeros(len(t))
    for name, weight, start in [("code", code_share, 4), ("conv", 1 - code_share, 6)]:
        v = pd.read_csv(folder / (name + ".csv"))[field].to_numpy(dtype=float)
        assert len(v) == 672 and v.min() > 0
        clock = t if local else t.tz_convert("UTC")
        idx = (
            (clock.dayofweek - start) * 96
            + clock.hour * 4
            + clock.minute // 15
            + shift * 4
        ) % 672
        mix += weight * v[idx] / v.mean()
    x = mix / mix.max()
    if floor is None:
        floor = ((annual_MWh / 8760) - 96 * x.mean()) / (1 - x.mean())
    return floor + (96 - floor) * x


# With constant efficiency and unlimited cycles, each stored MWh can offset
# at most one MWh of excess. Charge whenever there is headroom and discharge
# only against excess. Using energy early frees capacity for subsequent charging.
def run(name, load, power=pv, capacity=50, dt=0.25, cap=80, save=False):
    n = len(load)

    def dispatch(initial):
        soc = initial
        a = np.empty((n, 4))
        for i, net in enumerate(load - power):
            want = max(0, net - cap)
            out = min(20, soc / dt, want)
            charge = 0
            if out == 0:
                charge = min(20, max(0, cap - net), max(0, capacity - soc) / (0.9 * dt))
            soc += dt * (0.9 * charge - out)
            a[i] = max(0, net + charge - out), soc, charge, out
        return a

    a = dispatch(0)
    initial = a[-1, 1]
    a = dispatch(initial)
    assert abs(a[-1, 1] - initial) < 1e-6
    assert abs((a[:, 2] * 0.9 - a[:, 3]).sum()) < 1e-5
    grid, soc, charge, out = a.T
    assert soc.min() > -1e-6 and soc.max() <= capacity + 1e-6
    gap = np.maximum(grid - cap, 0)
    if save:
        pd.DataFrame(
            dict(
                demand_MW=load,
                PV_MW=power,
                charge_MW=charge,
                discharge_MW=out,
                end_soc_MWh=soc,
                grid_required_MW=grid,
                above_limit_MW=gap,
            ),
            index=t,
        ).to_csv(
            folder / "dispatch.csv", float_format="%.6f", index_label="Brussels_time"
        )
    return dict(
        case=name,
        demand_GWh=load.sum() * dt / 1000,
        solar_GWh=power.sum() * dt / 1000,
        excess_MWh=gap.sum() * dt,
        percent=100 * gap.sum() / load.sum(),
        hours=(gap > 1e-7).sum() * dt,
        peak_grid_MW=grid.max(),
    )


# Independent sizing check. Track the cumulative energy drawn from a full
# battery since the last opportunity to refill it, including the year boundary.
def required(net, limit):
    delta = net - limit
    if delta.max() > 20:
        return np.inf
    energy = np.maximum(delta, np.maximum(delta, -20) * 0.90) * 0.25
    if energy.sum() > 0:
        return np.inf
    cumulative = np.r_[0, np.cumsum(np.tile(energy, 2))]
    return np.max(cumulative - np.minimum.accumulate(cumulative))


def minlimit(net):
    lo, hi = 60, 96
    for _ in range(30):
        mid = (lo + hi) / 2
        if required(net, mid) > 50:
            lo = mid
        else:
            hi = mid
    return hi


# Align the Azure weekday high to Brussels local time, including daylight savings.
base = profile()
eu = profile(shift=5, local=True)
business = (t.dayofweek < 5) & (t.hour >= 8) & (t.hour < 18)
cases = []


def evaluate(name, demand, solar=pv, capacity=50, save=False):
    assert abs(demand.sum() / 4 - annual_MWh) < 0.001 and abs(demand.max() - 96) < 0.001
    result = run(name, demand, solar, capacity, save=save)
    result["minimum_usable_MWh_at_80MW"] = required(demand - solar, 80)
    result["minimum_cap_MW_with_50MWh"] = minlimit(demand - solar)
    result["business_hours_mean_MW"] = demand[business].mean()
    result["other_hours_mean_MW"] = demand[~business].mean()
    cases.append(result)


evaluate("Original UTC", base)
for shift in [7, 6, 5, 4, 3]:
    evaluate(
        "Local shift " + str(shift), profile(shift=shift, local=True), save=shift == 5
    )
evaluate("EU 75% coding", profile(0.75, shift=5, local=True))
evaluate("EU grid only", eu, pv * 0, 0)
evaluate("EU battery only", eu, pv * 0)
evaluate("EU PV only", eu, pv, 0)
evaluate("EU 75 MWh", eu, pv, 75)
assert run("check", eu, capacity=required(eu - pv, 80))["hours"] == 0
result = pd.DataFrame(cases)
print(result.drop(columns=["demand_GWh", "solar_GWh"]).round(5).to_string(index=False))
result.to_csv(folder / "results.csv", index=False)
frame = pd.read_csv(folder / "dispatch.csv")
assert (
    np.max(
        abs(
            frame.demand_MW
            - frame.PV_MW
            + frame.charge_MW
            - frame.discharge_MW
            - frame.grid_required_MW
        )
    )
    < 0.00001
)
frame["original_MW"] = base
week = (
    frame.loc[t.dayofweek < 5]
    .groupby(frame.Brussels_time.str[11:16])
    .mean(numeric_only=True)
)
week.to_csv(folder / "weekday.csv")
print(
    week[["demand_MW", "original_MW"]].idxmax(),
    week.iloc[::8][["demand_MW", "original_MW"]],
)
print(frame.groupby(frame.Brussels_time.str[:7]).above_limit_MW.sum() / 4)
print(frame.loc[frame.above_limit_MW > 0].Brussels_time.str[:10].nunique())
