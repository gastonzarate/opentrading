"""Re-corrida independiente de K3-12 por R (revisor). No importa el harness.

Calendario FOMC propio (reuniones programadas, último día, statement 14:00 ET), escrito a mano
desde federalreserve.gov; excluye la reunión cancelada del 17-18 mar 2020 y las no programadas.
CAR = log(close(A) / close(A-24h)) con velas 1h spot (índice = fin de vela, así close(A) es
anterior al statement). Placebo: anclas a la misma hora UTC, a >48 h de cualquier FOMC; se
sortean 72 por réplica (iid, 20 000 réplicas). También se empareja por régimen 200dMA.
"""
import glob
import os

import numpy as np
import pandas as pd

D = os.path.expanduser("~/.cache/opentrading-research/data")
rng = np.random.default_rng(20261028)

FOMC = """
2017-07-26 2017-09-20 2017-11-01 2017-12-13
2018-01-31 2018-03-21 2018-05-02 2018-06-13 2018-08-01 2018-09-26 2018-11-08 2018-12-19
2019-01-30 2019-03-20 2019-05-01 2019-06-19 2019-07-31 2019-09-18 2019-10-30 2019-12-11
2020-01-29 2020-04-29 2020-06-10 2020-07-29 2020-09-16 2020-11-05 2020-12-16
2021-01-27 2021-03-17 2021-04-28 2021-06-16 2021-07-28 2021-09-22 2021-11-03 2021-12-15
2022-01-26 2022-03-16 2022-05-04 2022-06-15 2022-07-27 2022-09-21 2022-11-02 2022-12-14
2023-02-01 2023-03-22 2023-05-03 2023-06-14 2023-07-26 2023-09-20 2023-11-01 2023-12-13
2024-01-31 2024-03-20 2024-05-01 2024-06-12 2024-07-31 2024-09-18 2024-11-07 2024-12-18
2025-01-29 2025-03-19 2025-05-07 2025-06-18 2025-07-30 2025-09-17 2025-10-29 2025-12-10
2026-01-28 2026-03-18 2026-04-29 2026-06-17 2026-07-29 2026-09-16 2026-10-28 2026-12-09
""".split()
ev = pd.DatetimeIndex([pd.Timestamp(f"{d} 14:00").tz_localize("America/New_York").tz_convert("UTC") for d in FOMC])

files = sorted(glob.glob(f"{D}/binance/spot/klines/BTCUSDT/1h/*.parquet"))
k = pd.concat(pd.read_parquet(f) for f in files).sort_index()
close = k["close"].astype(float)
close = close[~close.index.duplicated(keep="last")]
lc = np.log(close)

ev = ev[(ev - pd.Timedelta("48h") >= close.index[0]) & (ev <= close.index[-1])]
car = (lc.reindex(ev).to_numpy() - lc.reindex(ev - pd.Timedelta("24h")).to_numpy())
assert np.isfinite(car).all(), "faltan velas en algún evento"

# régimen: close diario 00:00 UTC vs SMA200, conocido al inicio de la ventana
daily = close[close.index.hour == 0]
reg = (daily > daily.rolling(200).mean()).where(daily.rolling(200).mean().notna())


def regime_at(ts):
    return reg.reindex(reg.index.union(ts)).ffill().reindex(ts).to_numpy()


cand = close.index[(close.index - pd.Timedelta("24h") >= close.index[0])]
dist = np.min(np.abs(cand.asi8[:, None] - ev.asi8[None, :]), axis=1)
cand = cand[dist > pd.Timedelta("48h").value]
ccar = lc.reindex(cand).to_numpy() - lc.reindex(cand - pd.Timedelta("24h")).to_numpy()
okc = np.isfinite(ccar)
cand, ccar = cand[okc], ccar[okc]


def placebo(ev_idx, ev_car, cand_idx, cand_car, by_regime: bool, n_rep=20000):
    ek = ev_idx.hour.astype(str)
    ck = cand_idx.hour.astype(str)
    if by_regime:
        ek = ek + "|" + pd.Index(regime_at(ev_idx - pd.Timedelta("24h"))).astype(str)
        ck = ck + "|" + pd.Index(regime_at(cand_idx - pd.Timedelta("24h"))).astype(str)
    tot = np.zeros(n_rep)
    for key in pd.unique(ek):
        m = int((ek == key).sum())
        pool = cand_car[np.asarray(ck == key)]
        tot += pool[rng.integers(0, len(pool), (n_rep, m))].sum(1)
    null = tot / len(ev_car)
    obs = ev_car.mean()
    c = null.mean()
    return dict(n=len(ev_car), car=round(obs, 5), placebo=round(c, 5),
                p_two=round((1 + (np.abs(null - c) >= abs(obs - c)).sum()) / (n_rep + 1), 4),
                p_one=round((1 + (null >= obs).sum()) / (n_rep + 1), 4))


if __name__ == "__main__":
    print("eventos", len(ev), str(ev[0]), str(ev[-1]))
    for br in (False, True):
        print("by_regime" if br else "hour_only", placebo(ev, car, cand, ccar, br))
    k60 = int(len(ev) * 0.6)
    split = ev[k60]
    for name, sl, cm in (("IS", slice(0, k60), cand < split), ("OOS", slice(k60, None), cand >= split)):
        print(name, str(ev[sl][0])[:10], placebo(ev[sl], car[sl], cand[cm], ccar[cm], True))
    s = pd.Series(car, index=ev)
    print("por año", s.groupby(s.index.year).mean().round(4).to_dict())
    print("sin 2020", placebo(ev[ev.year != 2020], car[ev.year != 2020], cand, ccar, True))
