"""Conciliación K2-08: R (K2-08_preaudit.py) vs T1 (tests/K2-08_robust.py).
Diferencias candidatas:
  a) retorno: T1 usa window_returns (log token - log BTC); R usa simple (r_token - r_BTC).
  b) universo WL: T1 no excluye del grupo WL los tokens que también son TGE; R sí.
  c) período: T1 desde 2024-04-01; R desde el primer TGE (2024-06-20).
  d) Sharpe: T1 = media/desvío por trade × sqrt(trades por año); R = cartera horaria por tiempo.
Se corre la misma permutación intra-mes (20000 réplicas, rng 20261028) en cada combinación.
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from harness.data import binance, binance_cms  # noqa: E402

H = pd.Timedelta("1h")
END_N = pd.Timestamp("2026-10-28")
a = binance_cms.articles(48)
a = a.assign(sym=a.title.str.extract(r"\(([A-Z0-9]{2,12})\)")[0]).dropna(subset=["sym"])
tge = a[a.title.str.contains(r"Introducing .* on Binance (?:HODLer Airdrops|Megadrop)", case=False, regex=True)].sort_values("release").drop_duplicates("sym")
wl = a[a.title.str.match(r"^Binance Will List ")].sort_values("release").drop_duplicates("sym")
both = set(tge.sym) & set(wl.sym)
btc = binance.klines("BTCUSDT", "1h", "spot", end=END_N)["close"]
rows = []
for grp, df in (("TGE", tge), ("WL", wl)):
    for _, r in df.iterrows():
        try:
            c = binance.klines(r.sym + "USDT", "1h", "spot", end=END_N)["close"]
        except Exception:
            continue
        if len(c) < 100:
            continue
        t0 = c.index[0] - H
        if r.release > t0 + H:
            continue
        e, x = t0 + H, t0 + 73 * H
        if x not in c.index or x not in btc.index:
            continue
        rt, rb = c[x] / c[e] - 1, btc[x] / btc[e] - 1
        rows.append({"grp": grp, "sym": r.sym, "t": t0, "simple": rt - rb, "log": np.log1p(rt) - np.log1p(rb)})
E = pd.DataFrame(rows)
wl_in_tge = E[(E.grp == "WL") & E.sym.isin(both)]
print(f"Tokens con artículo TGE y Will List: {len(both)}; de ellos en el grupo WL con evento válido: {len(wl_in_tge)} "
      f"(mismo instante que su TGE: {wl_in_tge.merge(E[E.grp == 'TGE'][['sym', 't']], on='sym', suffixes=('', '_tge')).eval('t == t_tge').sum()})")


def perm(D, col, n_rep=20000):
    D = D.assign(m=D.t.dt.strftime("%Y-%m"))
    D = D[D.groupby("m")["grp"].transform("nunique") == 2]
    lab, y = D.grp.to_numpy(), D[col].to_numpy()
    obs = y[lab == "TGE"].mean() - y[lab == "WL"].mean()
    idx = [np.where(D.m.to_numpy() == m)[0] for m in D.m.unique()]
    r = np.random.default_rng(20261028)
    reps = np.empty(n_rep)
    for i in range(n_rep):
        l2 = lab.copy()
        for ix in idx:
            l2[ix] = r.permutation(l2[ix])
        reps[i] = y[l2 == "TGE"].mean() - y[l2 == "WL"].mean()
    return len(D), D.m.nunique(), (lab == "TGE").sum(), (lab == "WL").sum(), y[lab == "WL"].mean(), obs, (1 + (np.abs(reps) >= abs(obs)).sum()) / (n_rep + 1)


print(f"\n{'retorno':7} {'excluye TGE de WL':17} {'desde':10} | n  meses nTGE nWL | AR WL    dif     p")
for col in ("log", "simple"):
    for excl in (False, True):
        for start in ("2024-04-01", str(E[E.grp == "TGE"].t.min().date())):
            D = E[E.t >= pd.Timestamp(start, tz="UTC")]
            if excl:
                D = D[~((D.grp == "WL") & D.sym.isin(both))]
            n, m, nt, nw, aw, d, p = perm(D, col)
            print(f"{col:7} {str(excl):17} {start:10} | {n:3} {m:5} {nt:4} {nw:3} | {aw:+.1%} {d:+.1%} {p:.3f}")
