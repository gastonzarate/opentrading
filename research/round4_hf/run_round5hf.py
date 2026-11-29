"""Ronda 5 HF — H19-H21, rebote en régimen alcista (PREREG_5hf.md, N acumulado 140). @quant.

    python research/round4_hf/run_round5hf.py

Usa las cachés de la ronda 4 y 4c. Salida: out/results_5hf.json, out/H19|H20|H21_daily.csv, out/DONE_5hf
(también si falla, con el traceback).
"""
import json
import math
import os
import traceback

import numpy as np
import pandas as pd

import hf_lib as L
import neff as NE
import run_round4 as R4
import run_round4b as R4B
import run_round4c as R4C

OUT = R4.OUT
N_TOTAL = 140
IS_END = L.OOS_START - pd.Timedelta("1D")
MID = L.START + (L.OOS_START - L.START) / 2
WF_START = pd.Timestamp("2022-01-01")


def ds(t, n, cost_mult=1.0, start=L.START, end=None):
    return L.daily_series(t, n_pairs=n, cost_mult=cost_mult, start=start, end=end)


def h19_trades(D, bull):
    parts = []
    for s, b, sig, hold in R4C.h12(D, 3, 24):
        t = L.trades_from_signals(b, R4B._filter(b, sig, bull), hold, D["funding"][s])
        if len(t):
            t["sym"] = s
            parts.append(t)
    return pd.concat(parts, ignore_index=True).sort_values("t_in").reset_index(drop=True)


def vol_weights(D, t):
    """w = min(2, mediana σ30 del universo / σ30 del símbolo), σ30 = desvío de ret 1h de 720 barras, conocido en la señal."""
    sig = pd.DataFrame({s: b["close"].pct_change().rolling(720).std().shift(1) for s, b in D["h1"].items() if len(b)})
    um = D["umask"].reindex(sig.index.normalize()).fillna(False)
    um.index = sig.index
    med = sig.where(um[sig.columns].astype(bool)).median(axis=1)
    t_sig = t["t_in"] - pd.Timedelta("1h")  # barra de señal (entrada en el open de la siguiente)
    s_sym = np.array([sig.at[ts, s] for ts, s in zip(t_sig, t["sym"])])
    s_med = med.reindex(t_sig).to_numpy()
    return np.minimum(2.0, s_med / s_sym)


def scale(t, w):
    t = t.copy()
    for c in ("gross", "funding", "net"):
        t[c] = t[c] * w
    t["legs"] = [{d: v * wi for d, v in legs.items()} for legs, wi in zip(t["legs"], w)]
    return t


def stats(d, t=None):
    eq = (1 + d).cumprod()
    weeks = max(1e-9, (d.index[-1] - d.index[0]).days / 7)
    out = {"pnl_pct": round(float(d.sum() * 100), 2), "sharpe": round(L.sharpe(d), 3),
           "maxdd_pct": round(float((eq / eq.cummax() - 1).min() * 100), 2)}
    if t is not None:
        out.update({"trades": int(len(t)), "ops_week": round(len(t) / weeks, 2),
                    "mean_gross_pct": round(float(t["gross"].mean() * 100), 4) if len(t) else 0.0,
                    "mean_net_pct": round(float(t["net"].mean() * 100), 4) if len(t) else 0.0})
    return out


def report(name, d_full, d_cost2, t, w_top, bull, e6):
    """d_full: serie diaria completa; t: trades con columna 'pw' (peso de portafolio de cada trade)."""
    end = d_full.index[-1]
    d_is = d_full[d_full.index <= IS_END]
    t_is = t[t["t_in"] < L.OOS_START]
    t_oos = t[t["t_in"] >= L.OOS_START]
    top2 = t_is["net"].nlargest(2).index
    isbull = bull.reindex(pd.to_datetime(t_is["t_in"]).dt.normalize()).fillna(False).to_numpy()
    bull_days = int(bull[(bull.index >= L.START) & (bull.index <= IS_END)].sum())
    ev = pd.concat([pd.Series(1, index=t_is["t_in"]), pd.Series(-1, index=t_is["t_out"])]).sort_index()
    return {
        "is": stats(d_is, t_is),
        "ops_week_bull_days": round(len(t_is) / (bull_days / 7), 2),
        "h1": stats(d_is[d_is.index < MID], t_is[t_is["t_in"] < MID]),
        "h2": stats(d_is[d_is.index >= MID.normalize()], t_is[t_is["t_in"] >= MID]),
        "is_cost_x2_pnl_pct": round(float(d_cost2[d_cost2.index <= IS_END].sum() * 100), 2),
        "is_pnl_ex_top2_pct": round(float((d_is.sum() - (t_is.loc[top2, "net"] * t_is.loc[top2, "pw"]).sum()) * 100), 2),
        "bull_net_pct": round(float(t_is["net"][isbull].mean() * 100), 3) if isbull.any() else None,
        "bear_trades": int((~isbull).sum()),
        "max_concurrent": int(ev.cumsum().max()) if len(ev) else 0,
        "years_pnl_pct": {str(y): round(float(g.sum() * 100), 2) for y, g in d_full.groupby(d_full.index.year)},
        "wf_full": stats(d_full[d_full.index >= WF_START]),
        "wf_cut_2026_05_31": stats(d_is[d_is.index >= WF_START]),
        "oos_contaminated": stats(d_full[d_full.index >= L.OOS_START], t_oos),
        "corr_exploit6": round(float(d_full.corr(e6.reindex(d_full.index).fillna(0))), 3),
        "dsr_n140": round(NE.dsr_v11(d_is, N_TOTAL), 3),
        "_d_is": d_is,
        "end": str(end.date()),
    }


def main():
    D = R4C.load()
    D["umask"] = R4C.universe_mask(D)
    raw = L.load()
    D6 = {"funding": raw["funding"], "h1": {s: L.resample(raw["k15"][s], "1h") for s in L.PAIRS}}
    bull = R4B.bull_by_day(L.resample(raw["k15"]["BTCUSDT"], "1D"))
    D6["bull"] = bull
    e6 = pd.read_csv(R4B.E6, index_col=0, parse_dates=True).iloc[:, 0]

    t19 = h19_trades(D, bull)
    t19["pw"] = 1 / 25
    w = vol_weights(D, t19)
    w = np.where(np.isfinite(w), w, 1.0)
    t21 = scale(t19, w)
    t21["pw"] = 1 / 25
    tm = R4C.h1m_trades(D6, 0.003)
    tm["pw"] = 1 / 6

    res = {"n_total": N_TOTAL, "vol_weight": {"mean": round(float(w.mean()), 3), "p10": round(float(np.quantile(w, 0.1)), 3),
                                                "p90": round(float(np.quantile(w, 0.9)), 3)}, "hyp": {}}
    d19, d19c = ds(t19, 25), ds(t19, 25, 2.0)
    d21, d21c = ds(t21, 25), ds(t21, 25, 2.0)
    dm, dmc = ds(tm, 6), ds(tm, 6, 2.0)
    d20, d20c = 0.5 * dm + 0.5 * d19, 0.5 * dmc + 0.5 * d19c
    t20 = pd.concat([tm.assign(pw=tm["pw"] * 0.5), t19.assign(pw=t19["pw"] * 0.5)], ignore_index=True)
    for hid, d, dc, t in (("H19", d19, d19c, t19), ("H20", d20, d20c, t20), ("H21", d21, d21c, t21)):
        res["hyp"][hid] = report(hid, d, dc, t, None, bull, e6)
        d.to_csv(os.path.join(OUT, f"{hid}_daily.csv"), header=["ret"])
        print(hid, res["hyp"][hid]["is"], res["hyp"][hid]["wf_full"], flush=True)

    # N efectivo con las 140 (complete linkage, corr > 0,5)
    M = pd.read_pickle(os.path.join(OUT, "neff_daily_is.pkl"))
    for hid, r in res["hyp"].items():
        M[f"5hf|{hid}|[]"] = r["_d_is"].reindex(M.index).fillna(0.0)
    C = M.corr().fillna(0.0)
    n_cmp = int(len(set(NE.clusters(C, "complete"))))
    n_avg = int(len(set(NE.clusters(C, "average"))))
    res["n_eff_complete_140"], res["n_eff_avg_140"] = n_cmp, n_avg
    res["corr_new_vs_old"] = {hid: {c: round(float(C.at[f"5hf|{hid}|[]", c]), 2)
                                    for c in ("4b|H1b|[3.5, 24]", "4c|H1m|[0.003]", "4c|H12|[3, 24]")}
                              for hid in res["hyp"]}
    res["sr0_annual"] = {str(n): round(NE.sr0_daily(len(M), n) * math.sqrt(365), 3) for n in (N_TOTAL, n_cmp, n_avg)}
    for r in res["hyp"].values():
        d = r.pop("_d_is")
        r["dsr_neff_complete"] = round(NE.dsr_v11(d, n_cmp), 3)
        r["dsr_neff_avg"] = round(NE.dsr_v11(d, n_avg), 3)
    json.dump(res, open(os.path.join(OUT, "results_5hf.json"), "w"), indent=1, default=str)
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    try:
        main()
        open(os.path.join(OUT, "DONE_5hf"), "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
    except Exception:  # noqa: BLE001
        open(os.path.join(OUT, "DONE_5hf"), "w").write("FAIL\n" + traceback.format_exc())
        raise
