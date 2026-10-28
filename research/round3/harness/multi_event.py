"""Event-study multi-activo: eventos (ts, símbolo) con CAR = retorno log del activo MENOS BTC en [t0, t0+H horas].

Mismo contrato de salida que `battery.event` (kind='event', mean, placebo_mean, p_placebo, oos, vol_normalized, by_year, pnl) para que
`verdict.write_result` lo trate igual. Placebo: para cada evento se sortea una ventana del MISMO activo, que no toque ninguna ventana
de evento de ese activo (± H), del mismo régimen BTC (close diario vs SMA200); la media de los n sorteos forma el null (n_placebo réplicas).
Causalidad: el evento se conoce en `ts`; la ventana empieza en la primera barra horaria cuyo fin es > ts.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def _regime(btc_1h: pd.Series) -> pd.Series:
    d = btc_1h.resample("1D").last().dropna()
    bull = (d > d.rolling(200).mean()).where(d.rolling(200).mean().notna())
    s = bull.copy(); s.index = s.index + pd.Timedelta("1D")  # conocido al cierre del día
    return s.reindex(btc_1h.index, method="ffill")


def multi_asset_event(prices: dict[str, pd.Series], btc: pd.Series, events: list[tuple[pd.Timestamp, str]], hours: int, *,
                      expected_sign: int, n_placebo: int = 3000, seed: int = 0, cost_rt: float = 0.0008, start_hours: int = 0) -> dict:
    rng = np.random.default_rng(seed)
    lb = np.log(btc.dropna()); lb.index = pd.DatetimeIndex(lb.index).tz_convert("UTC") if lb.index.tz else lb.index.tz_localize("UTC")
    reg = _regime(btc)
    x = {}
    for s, p in prices.items():
        lp = np.log(p.dropna())
        j = lp.index.intersection(lb.index)
        x[s] = (lp.reindex(j).diff() - lb.reindex(j).diff()).dropna()
    rows = []
    for ts, s in sorted(events):
        if s not in x:
            continue
        xs = x[s]
        t0 = pd.Timestamp(ts).ceil("h") + pd.Timedelta(hours=start_hours)
        w = xs[(xs.index > t0) & (xs.index <= t0 + pd.Timedelta(hours=hours))]
        if len(w) < max(1, int(0.8 * hours)):
            continue
        prior = xs[(xs.index <= t0)].iloc[-168:]
        if len(prior) < 100:
            continue
        rows.append((t0, s, float(w.sum()), float(prior.std() * np.sqrt(hours)), reg.asof(t0)))
    ev = pd.DataFrame(rows, columns=["t0", "sym", "car", "rv", "reg"])
    n = len(ev)
    if n < 5:
        return {"error": f"eventos insuficientes (n={n})", "n_events": n, "kind": "event"}
    H = pd.Timedelta(hours=hours)
    # candidatos por activo
    cand = {}
    for s in ev["sym"].unique():
        xs = x[s]; c = xs.rolling(hours).sum()  # c[t] = suma de las últimas `hours` barras que terminan en t
        t_end = c.dropna().index
        starts = t_end - H                      # t0 de la ventana
        evt = ev.loc[ev.sym == s, "t0"].to_numpy()
        ok = np.ones(len(t_end), bool)
        for e in evt:
            ok &= ~((starts < e + 2 * H) & (t_end > e - H))  # solapa con [e-H, e+2H]
        rv = xs.rolling(168).std().shift(hours) * np.sqrt(hours)
        d = pd.DataFrame({"car": c.reindex(t_end).to_numpy(), "rv": rv.reindex(t_end).to_numpy(), "t0": starts,
                          "reg": reg.reindex(starts, method="ffill").to_numpy()})
        cand[s] = d[ok].dropna(subset=["car"]).reset_index(drop=True)
    sgn = expected_sign

    def null_means(idx, norm=False):
        sub = ev.iloc[idx]; out = np.empty(n_placebo)
        pools = []
        for r in sub.itertuples():
            d = cand[r.sym]; m = d[d.reg == r.reg] if pd.notna(r.reg) else d
            m = m if len(m) else d
            v = (m["car"] / m["rv"]).to_numpy() if norm else m["car"].to_numpy()
            pools.append(v[np.isfinite(v)])
        for k in range(n_placebo):
            out[k] = np.mean([p[rng.integers(len(p))] for p in pools])
        return out

    def test(idx, norm=False):
        sub = ev.iloc[idx]
        v = (sub["car"] / sub["rv"]).to_numpy() if norm else sub["car"].to_numpy()
        v = v[np.isfinite(v)]
        m = float(np.mean(v))
        null = null_means(idx, norm)
        center = float(np.mean(null))
        p2 = (1 + np.sum(np.abs(null - center) >= abs(m - center) - 1e-15)) / (1 + n_placebo)
        p1 = (1 + np.sum(sgn * null >= sgn * m - 1e-15)) / (1 + n_placebo)
        return {"mean": m, "placebo_mean": center, "placebo_sd": float(np.std(null)), "p_placebo": float(p2), "p_one_sided": float(p1), "n": int(len(v))}

    allidx = np.arange(n)
    out = {"kind": "event", "window": [f"{start_hours}h", f"{start_hours + hours}h"], "n_events": n, "n_candidates": int(sum(len(d) for d in cand.values())),
           "match": ["asset", "regime"], "expected_sign": sgn}
    out.update(test(allidx))
    car = ev["car"].to_numpy()
    out["median"] = float(np.median(car)); out["hit_rate"] = float(np.mean(np.sign(car) == sgn))
    out["vol_normalized"] = test(allidx, norm=True)
    k = int(n * 0.6)
    out["oos"] = {"is": {**test(np.arange(0, k)), "from": str(ev["t0"].iloc[0])}, "oos": {**test(np.arange(k, n)), "from": str(ev["t0"].iloc[k])}}
    out["by_year"] = {str(y): float(v) for y, v in ev.groupby(ev["t0"].dt.year)["car"].mean().items()}
    out["by_symbol"] = {s: {"n": int(c), "mean": float(m)} for s, (c, m) in ev.groupby("sym")["car"].agg(["count", "mean"]).iterrows()}
    net = sgn * car - cost_rt
    yrs = max((ev["t0"].iloc[-1] - ev["t0"].iloc[0]).days / 365.25, 0.5)
    eq = np.cumsum(net)
    sh = float(np.mean(net) / np.std(net) * np.sqrt(n / yrs)) if np.std(net) > 0 else 0.0
    by = {}
    for name, flag in (("BULL", True), ("BEAR", False)):
        m = (ev["reg"] == flag).to_numpy()
        if m.sum() > 2 and np.std(net[m]) > 0:
            by[name] = {"sharpe": float(np.mean(net[m]) / np.std(net[m]) * np.sqrt(n / yrs)), "n": int(m.sum())}
    out["pnl"] = {"total": float(net.sum()), "sharpe": sh, "max_dd": float(np.min(eq - np.maximum.accumulate(np.r_[0, eq])[1:])),
                  "ann_return": float(net.sum() / yrs), "n_trades": int(n), "by_regime": by}
    out["range"] = [str(ev["t0"].iloc[0]), str(ev["t0"].iloc[-1])]
    out["events"] = [{"anchor": str(t), "sym": s, "car": float(c)} for t, s, c in zip(ev["t0"], ev["sym"], ev["car"])]
    return out
