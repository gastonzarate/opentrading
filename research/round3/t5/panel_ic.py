"""IC en panel (varios activos, corte transversal por fecha) con la forma de `battery.continuous`.

Para cada fecha de decisión d (cada `step`, por defecto = horizonte, sin solapar), señal(token) = último valor
con available_at <= d; retorno forward = log(P(d+h)/P(d)) del token menos el de BTC. Señal y retorno se pasan a
rangos y se demedian por fecha (corte transversal); IC = Spearman agrupado. Permutación: se baraja la señal
DENTRO de cada fecha (n_perm réplicas). OOS: primeras 60 % de fechas vs últimas 40 %. IC parcial: se regresan
(rangos) señal y retorno sobre la vol realizada de 30 d. P&L: long tokens con z > thr y short con z < -thr
(z por fecha), igual peso, 0.08 % RT por posición, hold = horizonte.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats as sps

from harness.align import asof, regime as _regime, to_daily_close, utc_index
from harness.pnl import DEFAULT_COST_RT


def _rank_demean(x: pd.Series, by: pd.Series) -> pd.Series:
    r = x.groupby(by).rank(pct=True)
    return r - r.groupby(by).transform("mean")


def _ic(sig: np.ndarray, ret: np.ndarray) -> float:
    if len(sig) < 5 or np.std(sig) == 0 or np.std(ret) == 0:
        return float("nan")
    return float(sps.spearmanr(sig, ret).statistic)


def _perm_p(df: pd.DataFrame, n_perm: int, rng) -> tuple[float, float]:
    ic0 = _ic(df["s"].to_numpy(), df["r"].to_numpy())
    g = df.sort_values("date")
    s_all, r_all = g["s"].to_numpy(), g["r"].to_numpy()
    bounds = np.r_[0, np.flatnonzero(g["date"].to_numpy()[1:] != g["date"].to_numpy()[:-1]) + 1, len(g)]
    r_rank = sps.rankdata(r_all)
    cnt = 0
    for _ in range(n_perm):
        sp = s_all.copy()
        for i in range(len(bounds) - 1):
            a, b = bounds[i], bounds[i + 1]
            sp[a:b] = rng.permutation(sp[a:b])
        v = np.corrcoef(sps.rankdata(sp), r_rank)[0, 1]
        if abs(v) >= abs(ic0) - 1e-12:
            cnt += 1
    return ic0, (1 + cnt) / (1 + n_perm)


def panel_continuous(signals: dict[str, pd.Series], prices: dict[str, pd.Series], benchmark: pd.Series, *,
                     horizon: str = "7D", step: str | None = None, expected_sign: int, thr: float = 0.7,
                     n_perm: int = 1000, seed: int = 0, cost_rt: float = DEFAULT_COST_RT, hour: int = 0,
                     min_names: int = 4, vol_days: int = 30) -> dict:
    rng = np.random.default_rng(seed)
    h = pd.Timedelta(horizon)
    st = pd.Timedelta(step) if step else h
    bench = benchmark.dropna().sort_index()
    bench.index = utc_index(bench.index)
    first = max(min(s.index.min() for s in signals.values()), bench.index[0]) + pd.Timedelta("100D")
    dates = pd.date_range(first.ceil("D") + pd.Timedelta(hours=hour), bench.index[-1] - h, freq=st)
    reg = _regime(to_daily_close(bench), 200)
    b0, b1 = asof(bench, dates).to_numpy(), asof(bench, dates + h).to_numpy()
    rows = []
    for tok, sig in signals.items():
        if tok not in prices:
            continue
        c = prices[tok].dropna().sort_index()
        c.index = utc_index(c.index)
        rv = np.log(to_daily_close(c)).diff().rolling(vol_days).std()
        df = pd.DataFrame({"date": dates, "token": tok, "sig": asof(sig, dates).to_numpy(),
                           "r_raw": np.log(asof(c, dates + h).to_numpy() / asof(c, dates).to_numpy()),
                           "b": np.log(b1 / b0), "rv": asof(rv, dates).to_numpy()})
        df["r"] = df["r_raw"] - df["b"]
        ok = (dates >= c.index[0] + pd.Timedelta("35D")) & (dates + h <= c.index[-1])
        rows.append(df[ok])
    D = pd.concat(rows, ignore_index=True).replace([np.inf, -np.inf], np.nan).dropna()
    D = D[D.groupby("date")["token"].transform("count") >= min_names].copy()
    D["s"] = _rank_demean(D["sig"], D["date"])
    D["r"] = _rank_demean(D["r"], D["date"])
    ic, p = _perm_p(D, n_perm, rng)
    dts = np.sort(D["date"].unique())
    cut = dts[int(len(dts) * 0.6)]
    isd, oosd = D[D["date"] < cut], D[D["date"] >= cut]
    v = _rank_demean(D["rv"], D["date"]).to_numpy()
    X = np.c_[np.ones(len(D)), v]
    res = lambda y: y - X @ np.linalg.lstsq(X, y, rcond=None)[0]  # noqa: E731
    Dp = D.assign(s=res(D["s"].to_numpy()), r=res(D["r"].to_numpy()))
    pic, pp = _perm_p(Dp, max(500, n_perm // 2), np.random.default_rng(seed + 1))

    z = (D["sig"] - D.groupby("date")["sig"].transform("mean")) / D.groupby("date")["sig"].transform("std").replace(0, np.nan)
    side = ((z > thr).astype(float) - (z < -thr).astype(float)) * expected_sign
    D["pnl"] = side * D["r_raw"] - side.abs() * cost_rt
    D["act"] = (side != 0).astype(float)
    g = D.groupby("date")
    pnl_d = (g["pnl"].sum() / g["act"].sum().replace(0, np.nan)).fillna(0.0)
    ppy = 365.25 / st.days
    mu, sd = float(pnl_d.mean()), float(pnl_d.std(ddof=1))
    eq = pnl_d.cumsum()
    regs = asof(reg, pnl_d.index).to_numpy()
    by = {}
    for lab, val in (("BULL", 1.0), ("BEAR", -1.0)):
        m = regs == val
        if m.sum() > 3:
            x = pnl_d[m]
            by[lab] = {"bars": int(m.sum()), "sharpe": float(x.mean() / x.std(ddof=1) * np.sqrt(ppy)) if x.std(ddof=1) > 0 else None}
    return {
        "kind": "continuous", "expected_sign": expected_sign, "primary": horizon, "decision": f"panel/{st.days}d",
        "range": [str(D["date"].min()), str(D["date"].max())], "n_tokens": int(D["token"].nunique()), "lookahead_probe": None,
        "horizons": {horizon: {
            "ic_overlap": ic, "hac_t_overlap": None, "ic_nonoverlap": ic, "p_perm": p,
            "n_overlap": int(len(D)), "n_nonoverlap": int(len(D)), "n_dates": int(len(dts)),
            "oos": {"is_ic": _ic(isd["s"].to_numpy(), isd["r"].to_numpy()), "oos_ic": _ic(oosd["s"].to_numpy(), oosd["r"].to_numpy()),
                    "oos_from": str(pd.Timestamp(cut))},
            "partial": {"ic": pic, "p_perm": pp, "controls": [f"rv{vol_days}d"]},
            "ic_by_token": {t: _ic(q["s"].to_numpy(), q["r"].to_numpy()) for t, q in D.groupby("token")},
        }},
        "pnl": {"cost_rt": cost_rt, "n_trades": int(D["act"].sum()), "total": float(eq.iloc[-1]),
                "sharpe": float(mu / sd * np.sqrt(ppy)) if sd > 0 else None, "ann_return": float(mu * ppy),
                "max_dd": float((eq - eq.cummax()).min()),
                "win_rate": float((pnl_d[pnl_d != 0] > 0).mean()) if (pnl_d != 0).any() else None,
                "by_regime": by, "note": f"long z>{thr}/short z<-{thr} por fecha, hold={horizon}, igual peso, signo {expected_sign}"},
    }
