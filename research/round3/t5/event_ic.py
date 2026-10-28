"""IC evento-a-evento: señal continua medida en el evento (p. ej. z de participación de una votación) contra el
retorno anormal forward del token (menos BTC) desde `t + start_off` hasta `t + end_off`. Misma forma de resultado que
`battery.continuous` (kind='continuous') para `verdict.write_result`.

- Una observación por evento; si hay eventos de un mismo token con ventanas que se solapan, se descartan los
  posteriores (greedy) para que la muestra sea NO solapada.
- Permutación: se baraja la señal dentro de cada token (conserva la media de cada token), n_perm réplicas.
- OOS: primer 60 % de eventos vs último 40 % (por fecha). IC parcial: rangos de señal y retorno regresados sobre la vol
  realizada 30 d previa del token.
- P&L: long si z > thr, short si z < -thr (signo esperado aplicado), 0.08 % RT por trade, igual peso.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats as sps

from harness.align import asof, realized_vol, regime as _regime, to_daily_close, utc_index
from harness.events import window_returns
from harness.pnl import DEFAULT_COST_RT


def _ic(a, b):
    return float(sps.spearmanr(a, b).statistic) if len(a) > 4 and np.std(a) > 0 and np.std(b) > 0 else float("nan")


def event_ic(events: pd.DataFrame, prices: dict, benchmark: pd.Series, start_off: str, end_off: str, *, expected_sign: int,
             thr: float = 1.0, n_perm: int = 2000, seed: int = 0, cost_rt: float = DEFAULT_COST_RT, zcol: str = "z",
             abs_ret: bool = False) -> dict:
    rng = np.random.default_rng(seed)
    s, e = pd.Timedelta(start_off), pd.Timedelta(end_off)
    bench = benchmark.dropna().sort_index()
    bench.index = utc_index(bench.index)
    reg = _regime(to_daily_close(bench), 200)
    rows = []
    for tok, g in events.groupby("token"):
        if tok not in prices:
            continue
        c = prices[tok].dropna().sort_index()
        c.index = utc_index(c.index)
        g = g.sort_values("t")
        last_end = None
        keep = []
        for t in g["t"]:
            if last_end is not None and t + s < last_end:
                keep.append(False)
                continue
            keep.append(True)
            last_end = t + e
        g = g[np.array(keep)]
        t = pd.DatetimeIndex(g["t"])
        r = window_returns(c, t, s, e).to_numpy() - window_returns(bench, t, s, e).to_numpy()
        rv = asof(realized_vol(to_daily_close(c), 30), t + s).to_numpy()
        rows.append(pd.DataFrame({"token": tok, "t": t, "z": g[zcol].to_numpy(), "r": r, "rv": rv,
                                  "reg": asof(reg, t + s).to_numpy()}))
    D = pd.concat(rows, ignore_index=True).replace([np.inf, -np.inf], np.nan).dropna().sort_values("t").reset_index(drop=True)
    n = len(D)
    D["y"] = np.abs(D["r"]) if abs_ret else D["r"]
    ic0 = _ic(D["z"], D["y"])
    cnt = 0
    for _ in range(n_perm):
        zp = D.groupby("token")["z"].transform(lambda x: rng.permutation(x.to_numpy()))
        if abs(_ic(zp, D["y"])) >= abs(ic0) - 1e-12:
            cnt += 1
    p = (1 + cnt) / (1 + n_perm)
    k = int(n * 0.6)
    isd, oosd = D.iloc[:k], D.iloc[k:]
    zr, yr, vr = (sps.rankdata(D[c]) for c in ("z", "y", "rv"))
    X = np.c_[np.ones(n), vr]
    res = lambda v: v - X @ np.linalg.lstsq(X, v, rcond=None)[0]  # noqa: E731
    rs, ry = res(zr), res(yr)
    pic = _ic(rs, ry)
    cnt = 0
    for _ in range(max(500, n_perm // 2)):
        if abs(_ic(rng.permutation(rs), ry)) >= abs(pic) - 1e-12:
            cnt += 1
    pp = (1 + cnt) / (1 + max(500, n_perm // 2))
    side = ((D["z"] > thr).astype(float) - (D["z"] < -thr).astype(float)) * expected_sign
    net = side * D["r"] - side.abs() * cost_rt
    act = net[side != 0]
    yrs = max((D["t"].iloc[-1] - D["t"].iloc[0]).days / 365.25, 0.25)
    mu, sd = (float(act.mean()), float(act.std(ddof=1))) if len(act) > 2 else (float("nan"), float("nan"))
    eq = act.cumsum()
    by = {}
    for lab, val in (("BULL", 1.0), ("BEAR", -1.0)):
        m = (D.loc[act.index, "reg"] == val).to_numpy()
        if m.sum() > 3:
            x = act[m]
            by[lab] = {"n_trades": int(m.sum()), "sharpe": float(x.mean() / x.std(ddof=1) * np.sqrt(len(act) / yrs)) if x.std(ddof=1) > 0 else None}
    h = f"{start_off}:{end_off}"
    return {
        "kind": "continuous", "expected_sign": expected_sign, "primary": h, "decision": "event", "range": [str(D['t'].iloc[0]), str(D['t'].iloc[-1])],
        "n_tokens": int(D["token"].nunique()), "lookahead_probe": None,
        "horizons": {h: {"ic_overlap": ic0, "hac_t_overlap": None, "ic_nonoverlap": ic0, "p_perm": p, "n_overlap": int(n), "n_nonoverlap": int(n),
                         "oos": {"is_ic": _ic(isd["z"], isd["y"]), "oos_ic": _ic(oosd["z"], oosd["y"]), "oos_from": str(D["t"].iloc[k])},
                         "partial": {"ic": pic, "p_perm": pp, "controls": ["rv30d"]},
                         "ic_by_token": {t: _ic(q["z"], q["y"]) for t, q in D.groupby("token") if len(q) > 8}}},
        "pnl": {"cost_rt": cost_rt, "n_trades": int(len(act)), "total": float(eq.iloc[-1]) if len(act) else 0.0,
                "sharpe": float(mu / sd * np.sqrt(len(act) / yrs)) if sd and sd > 0 else None,
                "ann_return": float(mu * len(act) / yrs) if len(act) else None, "max_dd": float((eq - eq.cummax()).min()) if len(act) else 0.0,
                "win_rate": float((act > 0).mean()) if len(act) else None, "by_regime": by,
                "note": f"long z>{thr} / short z<-{thr}, ventana [{start_off},{end_off}], signo {expected_sign}"},
    }
