"""Ronda 8E · cuota de volumen de Upbit vs Binance → perp cubierto con BTC (familia 42): PREREG_8E_upbitvol.md (4 variantes). @quant.
Basado en r8c_run.py (misma batería de controles).

    ~/.cache/opentrading_round4/venv/bin/python research/round4_hf/r8e_run.py

E: s_c = log(Σ24h vol KRW Upbit / tipo de cambio ÷ Σ24h quote_vol perp Binance) − lo mismo para BTC; z vs 720 h previas.
   z ≥ k → perp c con el lado y BTCUSDT con el contrario, 24 h (c ∈ ETH, XRP, DOGE; lado ∈ {−1, +1}; k ∈ {2; 3}).
Elige la mejor de las 4 por Sharpe IS (hasta 2026-05-31), escribe out/r8e_IS_frozen.json y recién entonces el OOS.
Controles (no suman a N): placebo de tiempo (corrimiento circular 7-180 días, 50 réplicas), ±20 % de k y H,
costos ×2, mitades, toro/oso, sin los 10 mejores días, WF 730/182 entre las 4, corr. diaria con la 6.
Salida: out/results_8E.json, out/daily_8E_IS.csv, out/DONE_8E.
"""
import json
import os
import traceback

import numpy as np
import pandas as pd

import hf_lib as L
import r5a_run as A
import run_round4b as R4B

OUT = A.OUT
N_TOTAL, N_ROUND = int(os.environ.get("N_TOTAL", 893)), 4
IS_END = A.IS_END
START = max(L.START, pd.Timestamp("2021-06-01"))
SEED = 20261130
R7Q = os.path.expanduser("~/.cache/opentrading_round4/r7p")
C8 = os.path.expanduser("~/.cache/opentrading_round4/r8c")
COINS = ["BTC", "ETH", "XRP", "DOGE"]


def load():
    raw = L.load()
    D = {"funding": raw["funding"], "h1": {}, "P": {}}
    for c in COINS:
        X = pd.read_parquet(os.path.join(R7Q, f"{c}USDT_1h.parquet")).asfreq("1h").ffill()
        D["h1"][c + "USDT"] = X[["open", "high", "low", "close"]]
    idx = D["h1"]["BTCUSDT"].index
    fx = pd.read_csv(os.path.join(C8, "dexkous.csv"))
    fx.columns = ["date", "krw"]
    fx["date"] = pd.to_datetime(fx["date"])
    fx = pd.to_numeric(fx["krw"], errors="coerce").set_axis(fx["date"]).dropna()
    days = pd.date_range(idx[0].normalize(), idx[-1].normalize(), freq="D")
    fx_prev = fx.reindex(fx.index.union(days)).ffill().shift(1).reindex(days)  # último dato con fecha < D
    fx_h = fx_prev.reindex(idx.normalize()).to_numpy()
    for c in COINS:
        U = pd.read_parquet(os.path.join(C8, f"upbit_{c}_1h.parquet"))["close"]
        U.index = pd.DatetimeIndex(U.index).as_unit(idx.unit) if hasattr(U.index, "as_unit") else U.index
        u = U.reindex(idx).ffill(limit=6)
        b = D["h1"][c + "USDT"].reindex(idx)["close"]
        D["P"][c] = u / (fx_h * b) - 1.0  # vela cerrada en t (inicio t, cierre t+1h): se decide al cierre
        uv = U.index  # noqa
        kv = pd.read_parquet(os.path.join(C8, f"upbit_{c}_1h.parquet"))["krw_vol"]
        kv.index = U.index
        kv = kv.reindex(idx).fillna(0.0).rolling(24, min_periods=20).sum()
        qv = pd.read_parquet(os.path.join(R7Q, f"{c}USDT_1h.parquet"))["quote_vol"].reindex(idx).fillna(0.0).rolling(24, min_periods=20).sum()
        D.setdefault("S", {})[c] = np.log((kv / fx_h).where(kv > 0) / qv.where(qv > 0))
    for c in ["ETH", "XRP", "DOGE"]:
        s = D["S"][c] - D["S"]["BTC"]
        mu = s.rolling(720, min_periods=500).mean().shift(1)
        sd = s.rolling(720, min_periods=500).std().shift(1)
        D.setdefault("Z", {})[c] = (s - mu) / sd
    return D


def _ev_k1(D, k):
    dP = D["P"]["BTC"] - D["P"]["BTC"].shift(24)
    return (dP >= k / 100).fillna(False).to_numpy()


def _ev_e(D, c, k):
    return (D["Z"][c] >= k).fillna(False).to_numpy()


def _ev_k2(D, c, k):
    R = D["P"][c] - D["P"]["BTC"]
    med = R.rolling(168, min_periods=120).median().shift(1)
    return ((R - med) >= k / 100).fillna(False).to_numpy()


def _trades(X, sig, H, fund, roll):
    if roll is not None:
        m = X.index >= START
        sig = sig.copy()
        sig[m] = np.roll(sig[m], roll)
    return L.trades_from_signals(X, sig, H, fund)


def run(D, h, p, sc=1.0, roll=None):
    fam, side, k, H = p
    H = max(1, int(round(H * sc)))
    k = k * sc
    idx = D["h1"]["BTCUSDT"].index
    pre = idx < START
    parts = []
    if fam == "K1":
        ev = _ev_k1(D, k)
        for s in ["BTCUSDT", "ETHUSDT"]:
            sig = np.where(ev, side, 0).astype(int)
            sig[pre] = 0
            t = _trades(D["h1"][s], sig, H, D["funding"][s], roll)
            t["pair"] = s
            parts.append(t)
    else:
        for c in ["ETH", "XRP", "DOGE"]:
            ev = _ev_e(D, c, k)
            sig = np.where(ev, side, 0).astype(int)
            sig[pre] = 0
            if roll is not None:
                m = idx >= START
                sig[m] = np.roll(sig[m], roll)
            a = L.trades_from_signals(D["h1"][c + "USDT"], sig, H, D["funding"][c + "USDT"])
            b = L.trades_from_signals(D["h1"]["BTCUSDT"], -sig, H, D["funding"]["BTCUSDT"])
            b = b.set_index("t_in").reindex(a["t_in"]).reset_index()
            assert b["net"].notna().all(), "patas desalineadas"
            t = a.copy()
            t["gross"] = a["gross"].to_numpy() + b["gross"].to_numpy()
            t["net"] = a["net"].to_numpy() + b["net"].to_numpy()
            legs = []
            for la, lb in zip(a["legs"], b["legs"]):
                m2 = dict(la)
                for d, v in lb.items():
                    m2[d] = m2.get(d, 0.0) + v
                legs.append(m2)
            t["legs"] = legs
            t["pair"] = c + "USDT/BTC"
            parts.append(t)
    return pd.concat(parts, ignore_index=True)


def overlap(D):
    o = {}
    for c in ["ETH", "XRP", "DOGE"]:
        a, b = _ev_e(D, c, 2.0), _ev_k2(D, c, 2.0)
        o[c] = {"jaccard": round(float((a & b).sum() / max(1, (a | b).sum())), 3), "ev_E": int(a.sum()), "ev_K2": int(b.sum())}
    return o


def npairs(p):
    return 2 if p[0] == "K1" else 3


def stats(t, start, end, p):
    d = L.daily_series(t, n_pairs=npairs(p), start=start, end=end)
    weeks = (d.index[-1] - d.index[0]).days / 7
    return d, {"trades": int(len(t)), "ops_week": round(len(t) / weeks, 2),
               "gross_pct": round(float(t["gross"].mean() * 100), 4) if len(t) else None,
               "net_pct": round(float(t["net"].mean() * 100), 4) if len(t) else None,
               "win": round(float((t["net"] > 0).mean()), 3) if len(t) else None,
               "pnl_pct": round(float(d.sum() * 100), 2), "sharpe": round(L.sharpe(d), 3),
               "maxdd_pct": round(L.max_dd(d) * 100, 2)}


G = [("K2", -1, 2.0, 24), ("K2", -1, 3.0, 24), ("K2", 1, 2.0, 24), ("K2", 1, 3.0, 24)]  # "K2" = rama de pata cubierta
HYP = {"E": G}


def main():
    D = load()
    e6 = pd.read_csv(R4B.E6, index_col=0, parse_dates=True).iloc[:, 0]
    btc_d = L.resample(L.load()["k15"]["BTCUSDT"], "1D")["close"]
    bull = (btc_d > btc_d.rolling(200).mean()).shift(1).fillna(False)
    end = D["h1"]["BTCUSDT"].index[-1].normalize() - pd.Timedelta("1D")
    prem = {c: {"mean_pp": round(float(D["P"][c][(D["P"][c].index >= START) & (D["P"][c].index <= IS_END)].mean() * 100), 3),
                "nan_frac": round(float(D["P"][c].isna().mean()), 3)} for c in COINS}
    res = {"n_total": N_TOTAL, "n_round": N_ROUND, "cost_rt": L.COST, "data_end": str(end.date()), "premium_is": prem, "overlap": overlap(D), "hyp": {}}
    frozen, fulls = {}, {}
    rng = np.random.default_rng(SEED)
    for h, grid in HYP.items():
        rows = []
        for p in grid:
            full = run(D, h, p)
            rows.append({"params": list(p), "_full": full, "_t": full[full["t_in"] < L.OOS_START].reset_index(drop=True)})
        ds = [stats(r["_t"], START, IS_END, tuple(r["params"])) for r in rows]
        j = int(np.argmax([x[1]["sharpe"] for x in ds]))
        d, st = ds[j]
        bp = tuple(rows[j]["params"])
        r = {"best": list(bp), "grid": [{"params": rr["params"], **x[1]} for rr, x in zip(rows, ds)], "is": st}
        wt, segs = R4B.walk_forward(rows, IS_END + pd.Timedelta("1D"))
        wd = L.daily_series(wt, n_pairs=2, start=pd.Timestamp("2022-01-01"), end=IS_END)
        r["wf"] = {"sharpe": round(L.sharpe(wd), 3), "pnl_pct_aprox": round(float(wd.sum() * 100), 2),
                   "ops": int(len(wt)), "segs": [x["params"] for x in segs]}
        r["dsr_N%d" % N_TOTAL] = A.VD.dsr(d, N_TOTAL)
        r["dsr_Nround"] = A.VD.dsr(d, N_ROUND)
        o = e6.reindex(d.index).fillna(0)
        m = (d != 0) | (o != 0)
        r["corr_e6"] = round(float(d[m].corr(o[m])), 3) if m.sum() > 30 else None
        bm = bull.reindex(d.index).fillna(False).astype(bool)
        r["pnl_bull_pct"], r["pnl_bear_pct"] = round(float(d[bm].sum() * 100), 2), round(float(d[~bm].sum() * 100), 2)
        r["x2_pnl_pct"] = round(float(L.daily_series(rows[j]["_t"], n_pairs=npairs(bp), start=START, end=IS_END, cost_mult=2 if bp[0] == "K1" else 3).sum() * 100), 2)
        half = pd.Timestamp("2023-12-01")
        r["halves_pnl_pct"] = [round(float(d[d.index < half].sum() * 100), 2), round(float(d[d.index >= half].sum() * 100), 2)]
        rob = {}
        for sc in (0.8, 1.2):
            tt = run(D, h, bp, sc)
            rob[str(sc)] = stats(tt[tt["t_in"] < L.OOS_START], START, IS_END, bp)[1]
        r["robust_pm20"] = rob
        tt = rows[j]["_t"]
        ep = 0
        for _, g in tt.groupby("pair" if bp[0] == "K2" else (lambda _: 0)):
            ti = pd.to_datetime(g["t_in"]).sort_values()
            ep += int(1 + (ti.diff() > pd.Timedelta("24h")).sum()) if len(ti) else 0
        r["episodes_is"] = ep if bp[0] == "K2" else int(1 + (pd.to_datetime(tt.loc[tt["pair"] == "BTCUSDT", "t_in"]).sort_values().diff() > pd.Timedelta("24h")).sum())
        r["by_pair"] = {str(s): {"trades": int((tt["pair"] == s).sum()), "net_pct": round(float(tt.loc[tt["pair"] == s, "net"].mean() * 100), 4)} for s in tt["pair"].unique()}
        r["is_sin_top10_dias_pct"] = round(float(d.sort_values().iloc[:-10].sum() * 100), 2)
        ps = []
        for _ in range(50):
            sh = int(rng.integers(7 * 24, 180 * 24))
            pt = run(D, h, bp, roll=sh)
            ps.append(stats(pt[pt["t_in"] < L.OOS_START], START, IS_END, bp)[1]["sharpe"])
        r["placebo_time"] = {"n": 50, "mean_sharpe": round(float(np.mean(ps)), 3),
                             "p": round(float(np.mean(np.array(ps) >= st["sharpe"])), 3)}
        d.to_csv(os.path.join(OUT, "daily_8E_IS.csv"), header=["pnl"])
        fulls[h], frozen[h], res["hyp"][h] = (rows[j]["_full"], bp), list(bp), r
        print(h, r["best"], st, "WF", r["wf"]["sharpe"], "placebo", r["placebo_time"], flush=True)
    json.dump({"frozen_at": pd.Timestamp.now("UTC").isoformat(), "variants": frozen},
              open(os.path.join(OUT, "r8e_IS_frozen.json"), "w"), indent=1)
    for h, (full, bp) in fulls.items():  # OOS sellado hasta aquí
        oos = full[full["t_in"] >= L.OOS_START]
        res["hyp"][h]["oos"] = stats(oos, L.OOS_START, end, bp)[1] if len(oos) else {"trades": 0}
    json.dump(res, open(os.path.join(OUT, "results_8E.json"), "w"), indent=1, default=str)


if __name__ == "__main__":
    try:
        main()
        open(os.path.join(OUT, "DONE_8E"), "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
    except Exception:  # noqa: BLE001
        open(os.path.join(OUT, "DONE_8E"), "w").write("FAIL\n" + traceback.format_exc())
        raise
