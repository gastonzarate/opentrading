"""Event-study en panel (varios tokens) con placebo emparejado por token, régimen y hora.

El resultado tiene la misma forma que `harness.battery.event`, así que `verdict.write_result`
lo acepta. Retorno anormal = log-retorno del token menos log-retorno del benchmark (BTC) en la
misma ventana, salvo `benchmark=None` (retorno bruto). Causalidad: la ventana [start_off, end_off]
se mide desde `t` (available_at del evento, instante público); si start_off < 0 el evento debe
ser anticipable por calendario publicado.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats as sps

from harness.align import asof, cut_to_data_end, realized_vol, regime as _regime, to_daily_close, utc_index
from harness.events import window_returns
from harness.pnl import DEFAULT_COST_RT


def _clean(c: pd.Series) -> pd.Series:
    c = c.dropna().sort_index()
    c.index = utc_index(c.index)
    return c[~c.index.duplicated()]


def panel_event(
    prices: dict[str, pd.Series],
    events: pd.DataFrame,
    start_off: str,
    end_off: str,
    *,
    expected_sign: int,
    benchmark: pd.Series | None = None,
    n_placebo: int = 3000,
    seed: int = 0,
    match_hour: bool = True,
    oos_frac: float = 0.6,
    cost_rt: float = DEFAULT_COST_RT,
    min_events: int = 8,
    sign_col: str | None = None,
) -> dict:
    """events: DataFrame con columnas `token`, `t` (UTC) y opcional `sign_col` (+1/-1) que
    invierte el signo esperado por evento (p. ej. entra/sale)."""
    s, e = pd.Timedelta(start_off), pd.Timedelta(end_off)
    win = e - s
    prices = {k: cut_to_data_end(_clean(v)) for k, v in prices.items()}
    benchmark = cut_to_data_end(_clean(benchmark)) if benchmark is not None else None
    bench = _clean(benchmark) if benchmark is not None else None
    reg_src = to_daily_close(bench if bench is not None else _clean(next(iter(prices.values()))))
    regime = _regime(reg_src, 200)

    recs = []
    cand = {}
    ev = events.copy()
    ev["t"] = utc_index(pd.DatetimeIndex(ev["t"]))
    ev = ev[ev["t"].isin(cut_to_data_end(pd.DatetimeIndex(ev["t"])))]
    if sign_col is None:
        ev["_side"] = 1.0
        sign_col = "_side"
    for tok, g in ev.groupby("token"):
        if tok not in prices:
            continue
        c = _clean(prices[tok])
        step = pd.Timedelta(int(np.median(np.diff(c.index.asi8))))
        g = g.sort_values("t")
        t = pd.DatetimeIndex(g["t"])
        r_ev = window_returns(c, t, s, e)
        if bench is not None:
            r_ev = r_ev - window_returns(bench, t, s, e).to_numpy()
        grid = c.index[(c.index + s >= c.index[0]) & (c.index + e <= c.index[-1])]
        if len(grid) == 0:
            continue
        lo = np.sort((t + s - win).asi8)
        hi_all = (t + e + win).asi8[np.argsort((t + s - win).asi8)]
        hi_cummax = np.maximum.accumulate(hi_all)
        g0, g1 = (grid + s).asi8, (grid + e).asi8
        j = np.searchsorted(lo, g1, side="right") - 1
        clash = (j >= 0) & (g0 <= hi_cummax[np.clip(j, 0, None)])
        cg = grid[~clash]
        r_c = window_returns(c, cg, s, e)
        if bench is not None:
            r_c = r_c - window_returns(bench, cg, s, e).to_numpy()
        ok = r_c.notna().to_numpy()
        cg, r_c = cg[ok], r_c.to_numpy()[ok]
        if len(cg) < 20:
            continue
        rv = realized_vol(c, max(10, int(pd.Timedelta("30D") / step)))
        bars = max(1.0, win.value / step.value)
        reg_c = asof(regime, cg + s).to_numpy()
        vol_c = asof(rv, cg + s).to_numpy() * np.sqrt(bars)
        cand[tok] = (cg, r_c, reg_c, vol_c)
        reg_e = asof(regime, t + s).to_numpy()
        vol_e = asof(rv, t + s).to_numpy() * np.sqrt(bars)
        sg = g[sign_col].to_numpy(dtype=float)
        rr = r_ev.to_numpy()
        for k in range(len(t)):
            if np.isfinite(rr[k]):
                recs.append((tok, t[k], rr[k], reg_e[k], vol_e[k], sg[k]))
    n = len(recs)
    if n < min_events:
        return {"kind": "event", "error": f"eventos insuficientes (n={n})", "n_events": n}
    df = pd.DataFrame(recs, columns=["token", "t", "ret", "reg", "vol", "side"]).sort_values("t").reset_index(drop=True)
    df["adj"] = df["ret"] * df["side"] * expected_sign  # + = favorable al mecanismo

    def key(reg, hour):
        reg = int(np.nan_to_num(reg, nan=0))
        return f"{reg}|{hour}" if match_hour else str(reg)

    cand_df = {tok: pd.DataFrame({"r": v[1], "reg": np.nan_to_num(v[2], nan=0).astype(int), "vol": v[3],
                                  "hour": (v[0] + s).hour}, index=v[0]) for tok, v in cand.items()}

    def cluster_stat(sub, normalise):
        """Media de medias por cluster (eventos con el mismo instante t pesan una vez)."""
        x = sub["adj"] / sub["vol"] if normalise else sub["adj"]
        return x.groupby(sub["t"]).mean()

    def null_means(sub, normalise, period, rng):
        """Réplicas del estadístico bajo placebo: por cluster se sortea UNA fecha común (mismo
        régimen y hora) para todos sus tokens; así la correlación entre tokens del mismo anuncio
        se respeta y el p-valor no se infla."""
        total = np.zeros(n_placebo)
        cnt = 0
        for t0, g in sub.groupby("t"):
            idxs, frames = None, []
            for r in g.itertuples():
                if r.token not in cand_df:
                    continue
                cd = cand_df[r.token]
                m = (cd["reg"].to_numpy() == int(np.nan_to_num(r.reg, nan=0)))
                if match_hour:
                    m &= cd["hour"].to_numpy() == (r.t + s).hour
                if period is not None:
                    m &= (cd.index >= period[0]) & (cd.index < period[1])
                sel = cd.index[m]
                idxs = sel if idxs is None else idxs.intersection(sel)
                frames.append((r, cd))
            if not frames:
                continue
            if idxs is None or len(idxs) < 3:      # sin fecha común: cada token sortea la suya
                vals = np.zeros(n_placebo)
                ntok = 0
                for r, cd in frames:
                    m = np.ones(len(cd), bool) if period is None else ((cd.index >= period[0]) & (cd.index < period[1]))
                    x = cd["r"].to_numpy()[m] * r.side * expected_sign
                    if normalise:
                        v = cd["vol"].to_numpy()[m]
                        ok = np.isfinite(v) & (v > 0)
                        x = x[ok] / v[ok]
                    if len(x):
                        vals += x[rng.integers(0, len(x), size=n_placebo)]
                        ntok += 1
                if ntok:
                    total += vals / ntok
                    cnt += 1
                continue
            draw = rng.integers(0, len(idxs), size=n_placebo)
            chosen = idxs[draw]
            vals = np.zeros(n_placebo)
            ntok = 0
            for r, cd in frames:
                rr = cd["r"].reindex(idxs).to_numpy()[draw] * r.side * expected_sign
                if normalise:
                    v = cd["vol"].reindex(idxs).to_numpy()[draw]
                    v = np.where(np.isfinite(v) & (v > 0), v, np.nan)
                    rr = rr / v
                vals += np.nan_to_num(rr, nan=0.0)
                ntok += 1
            total += vals / ntok
            cnt += 1
        return total / max(cnt, 1)

    def test(sub, normalise=False, period=None, seed_=0):
        rng = np.random.default_rng(seed + seed_)
        if normalise:
            sub = sub[np.isfinite(sub["vol"]) & (sub["vol"] > 0)]
        obs = float(cluster_stat(sub, normalise).mean())
        null = null_means(sub, normalise, period, rng)
        center = float(np.mean(null))
        p_two = (1 + np.sum(np.abs(null - center) >= abs(obs - center) - 1e-15)) / (1 + n_placebo)
        p_one = (1 + np.sum(null >= obs - 1e-15)) / (1 + n_placebo)
        return {"mean": obs * expected_sign, "placebo_mean": center * expected_sign, "placebo_sd": float(np.std(null)),
                "p_placebo": float(p_two), "p_one_sided": float(p_one), "n": int(len(sub)),
                "n_clusters": int(sub["t"].nunique())}

    out = {"kind": "event", "window": [str(start_off), str(end_off)], "n_events": n, "expected_sign": expected_sign,
           "n_tokens": int(df["token"].nunique()), "n_candidates": int(sum(len(v[0]) for v in cand.values())),
           "match": ["token", "regime"] + (["hour"] if match_hour else [])}
    out.update(test(df))
    out["median"] = float(np.median(df["ret"] * df["side"]))
    out["hit_rate"] = float(np.mean(df["adj"] > 0))
    out["sign_test_p"] = float(sps.binomtest(int((df["adj"] > 0).sum()), n, 0.5).pvalue)
    daily = df.groupby(df["t"].dt.floor("D"))["adj"].mean()
    out["t_clustered_day"] = float(sps.ttest_1samp(daily, 0.0).statistic) if len(daily) > 2 else None
    out["n_event_days"] = int(len(daily))
    out["vol_normalized"] = test(df, normalise=True, seed_=1)
    k = int(n * oos_frac)
    split = df["t"].iloc[k] if k < n else df["t"].iloc[-1] + pd.Timedelta(1, "ns")
    out["oos"] = {}
    tmin, tmax = pd.Timestamp("1970-01-01", tz="UTC"), pd.Timestamp("2100-01-01", tz="UTC")
    for name, sub, per in (("is", df.iloc[:k], (tmin, split)), ("oos", df.iloc[k:], (split, tmax))):
        if len(sub) >= 3:
            r = test(sub, period=per, seed_=2)
            r["from"] = str(sub["t"].iloc[0])
            out["oos"][name] = r
    out["by_year"] = {str(y): float(v) for y, v in (df["ret"] * df["side"]).groupby(df["t"].dt.year).mean().items()}
    net = df["adj"].to_numpy() - cost_rt
    span_years = max((df["t"].iloc[-1] - df["t"].iloc[0]).days / 365.25, 0.25)
    per_year = n / span_years
    mu, sd = float(np.mean(net)), float(np.std(net, ddof=1))
    reg_lab = np.where(np.nan_to_num(df["reg"].to_numpy(dtype=float), nan=0) > 0, "BULL", "BEAR")
    by = {}
    for lab in ("BULL", "BEAR"):
        m = reg_lab == lab
        if m.sum() > 2:
            x = net[m]
            sdx = np.std(x, ddof=1)
            by[lab] = {"n_trades": int(m.sum()), "mean_net": float(np.mean(x)),
                       "sharpe": float(np.mean(x) / sdx * np.sqrt(per_year)) if sdx > 0 else None}
    eq = np.cumsum(net)
    out["pnl"] = {"cost_rt": cost_rt, "n_trades": int(n), "total": float(eq[-1]), "avg_trade": mu,
                  "win_rate": float(np.mean(net > 0)), "sharpe": float(mu / sd * np.sqrt(per_year)) if sd > 0 else None,
                  "ann_return": float(mu * per_year), "max_dd": float((eq - np.maximum.accumulate(eq)).min()),
                  "by_regime": by, "note": "P&L por evento, 1 unidad de notional por trade, trades solapados no se netean"}
    out["range"] = [str(df["t"].iloc[0]), str(df["t"].iloc[-1])]
    out["events"] = [{"token": r.token, "anchor": str(r.t), "ret": float(r.ret)} for r in df.itertuples()]
    return out
