"""Ronda 8b HF (T-31): F1 TSMOM vol-target, F2 pares, F3 ruptura tras compresión, F4 rotación BTC/alts (PREREG_8.md, N=504).

    ~/.cache/opentrading_round4/venv/bin/python research/round4_hf/run_round8.py

Salida: out/results_8.json, out/daily_8_<id>.csv y out/DONE_8 (también si falla).
"""
import importlib.util
import json
import os
import traceback

import numpy as np
import pandas as pd

import hf_lib as L
import run_round4 as R4
import run_round4b as R4B
import run_round5hf as R5

OUT = R4.OUT
N_TOTAL = 504
PRINCIPAL = {"F1": 0.00075, "F2": 0.00075, "F3": 0.00106, "F4": 0.00075}
GRID = {"F1": [0.5, 1.0], "F2": [2.0, 2.5], "F3": [0.10, 0.20], "F4": [0.03, 0.06]}
ALTS = ("ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "DOGEUSDT")
PAIRS2 = (("ETHUSDT", "BTCUSDT"), ("SOLUSDT", "ETHUSDT"), ("SOLUSDT", "BTCUSDT"), ("BNBUSDT", "BTCUSDT"))
X7 = "/Users/gaston/Documents/Code/opentrading/research/validation/out/x7_repro_daily_univ.csv"
R7C = "/Users/gaston/orca/workspaces/opentrading/round7/research/round7/out/daily_R7c.csv"

_spec = importlib.util.spec_from_file_location(
    "vdsr", "/Users/gaston/Documents/Code/opentrading/research/validation/dsr.py")
VD = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(VD)


def runlen(cond):
    """r[i] = cantidad de True consecutivos desde i (incluido)."""
    c = np.asarray(cond, dtype=bool)
    r = np.zeros(len(c), dtype=int)
    for i in range(len(c) - 1, -1, -1):
        r[i] = (r[i + 1] + 1 if i + 1 < len(c) else 1) if c[i] else 0
    return r


def scale(t, w_at_entry):
    """Multiplica legs y net de cada trade por el peso fijado en la barra de señal (serie indexada por t_in)."""
    if t.empty:
        return t
    t = t.copy()
    w = w_at_entry.reindex(pd.to_datetime(t["t_in"])).fillna(0).to_numpy()
    t["legs"] = [{k: v * wi for k, v in lg.items()} for lg, wi in zip(t["legs"], w)]
    for c in ("gross", "funding", "net"):
        t[c] = t[c] * w
    t["w"] = w
    return t


def entry_w(bars, w):
    """peso decidido al cierre de i -> indexado por el open de i+1 (t_in)."""
    return pd.Series(np.asarray(w, dtype=float)[:-1], index=bars.index[1:])


def f1(D, a):
    out = []
    for s in L.PAIRS:
        b = D["h4"][s]
        c = b["close"]
        sc = sum(np.sign(c / c.shift(n) - 1) for n in (6, 18, 42, 84)) / 4
        lo, sh = (sc >= a).to_numpy(), (sc <= -a).to_numpy()
        sig = np.where(lo, 1, np.where(sh, -1, 0))
        hold = np.minimum(np.where(lo, runlen(lo), runlen(sh)), 84)
        vol = np.log(c).diff().rolling(180).std() * np.sqrt(6)
        w = np.minimum(2.0, 0.02 / vol).fillna(0).to_numpy()
        sig[np.isnan(sc.to_numpy()) | (w == 0)] = 0
        t = L.trades_from_signals(b, sig, hold, D["funding"][s])
        out.append(scale(t, entry_w(b, w)))
    t = pd.concat(out, ignore_index=True)
    t["op"] = 1
    return t


def f2(D, k):
    out = []
    for a_, b_ in PAIRS2:
        A, B = D["h4"][a_], D["h4"][b_]
        idx = A.index.intersection(B.index)
        A, B = A.loc[idx], B.loc[idx]
        la, lb = np.log(A["close"]), np.log(B["close"])
        beta = (la.rolling(180).cov(lb) / lb.rolling(180).var()).clip(0, 3)
        spr = la - beta * lb
        z = ((spr - spr.rolling(180).mean()) / spr.rolling(180).std()).to_numpy()
        sig = np.where(z >= k, -1, np.where(z <= -k, 1, 0))
        sig[np.isnan(z)] = 0
        inside = ~(np.abs(np.nan_to_num(z, nan=0.0)) < 0.5)
        hold = np.minimum(runlen(inside), 30)
        ta = L.trades_from_signals(A, sig, hold, D["funding"][a_])
        tb = L.trades_from_signals(B, -sig, hold, D["funding"][b_])
        ta["op"] = 1
        tb = scale(tb, entry_w(B, beta.fillna(0).to_numpy()))
        tb["op"] = 0
        out += [ta, tb]
    return pd.concat(out, ignore_index=True)


def f3(D, p):
    out = []
    for s in L.PAIRS:
        b = D["h4"][s]
        c = b["close"]
        m, sd = c.rolling(20).mean(), c.rolling(20).std()
        bw = sd / m
        pr = bw.rolling(180).apply(lambda x: (x[:-1] < x[-1]).mean(), raw=True)
        comp = (pr <= p).astype(float).shift(1).rolling(6).max().fillna(0).astype(bool)
        sig = np.where(comp & (c > m + 2 * sd), 1, np.where(comp & (c < m - 2 * sd), -1, 0))
        t = L.trades_from_signals(b, sig, 12, D["funding"][s])
        t["op"] = 1
        out.append(t)
    return pd.concat(out, ignore_index=True)


def f4(D, x):
    idx = D["h4"]["BTCUSDT"].index
    for s in ALTS:
        idx = idx.intersection(D["h4"][s].index)
    r7 = {s: (D["h4"][s].loc[idx, "close"] / D["h4"][s].loc[idx, "close"].shift(42) - 1) for s in L.PAIRS}
    m = (r7["BTCUSDT"] - sum(r7[s] for s in ALTS) / len(ALTS)).to_numpy()
    at00 = (idx.hour == 20)
    sig = np.where(at00 & (m >= x), 1, np.where(at00 & (m <= -x), -1, 0))
    sig[np.isnan(m)] = 0
    b = D["h4"]["BTCUSDT"].loc[idx]
    tb = L.trades_from_signals(b, sig, 6, D["funding"]["BTCUSDT"])
    tb["op"] = 1
    out = [tb]
    for s in ALTS:
        bs = D["h4"][s].loc[idx]
        ta = scale(L.trades_from_signals(bs, -sig, 6, D["funding"][s]), pd.Series(0.2, index=idx))
        ta["op"] = 0
        out.append(ta)
    return pd.concat(out, ignore_index=True)


FN = {"F1": f1, "F2": f2, "F3": f3, "F4": f4}


def daily(t, end=None):
    return L.daily_series(t, start=L.START, end=end or R5.IS_END)


def stats(t, d):
    h1, h2 = d[d.index < R5.MID], d[d.index >= R5.MID]
    ops = t[t["op"] == 1]
    weeks = (d.index[-1] - d.index[0]).days / 7
    w = t["w"] if "w" in t else pd.Series(1.0, index=t.index)
    return {"trades": int(len(ops)), "ops_week": round(len(ops) / weeks, 2),
            "net_pct_per_unit": round(float(t["net"].sum() / max(1e-9, w.sum()) * 100), 4) if len(t) else None,
            "gross_pct_per_unit": round(float(t["gross"].sum() / max(1e-9, w.sum()) * 100), 4) if len(t) else None,
            "pnl_pct": round(float(d.sum() * 100), 2), "sharpe": round(L.sharpe(d), 3),
            "maxdd_pct": round(L.max_dd(d) * 100, 2),
            "h1_pnl": round(float(h1.sum() * 100), 2), "h2_pnl": round(float(h2.sum() * 100), 2)}


def corr(d, o):
    o = o.reindex(d.index).fillna(0)
    m = (d != 0) | (o != 0)
    return round(float(d[m].corr(o[m])), 3) if m.sum() > 30 else None


def main():
    raw = L.load()
    D = {"funding": raw["funding"], "h4": {s: L.resample(raw["k15"][s], "4h") for s in L.PAIRS}}
    btc_d = L.resample(raw["k15"]["BTCUSDT"], "1D")["close"]
    bull = (btc_d > btc_d.rolling(200).mean()).shift(1).fillna(False)
    end = pd.Timestamp(raw["k15"]["BTCUSDT"].index[-1]).normalize() - pd.Timedelta("1D")
    others = {"e6": pd.read_csv(R4B.E6, index_col=0, parse_dates=True).iloc[:, 0],
              "X7": pd.read_csv(X7, index_col=0, parse_dates=True)["pnl"],
              "R7c": pd.read_csv(R7C, index_col=0, parse_dates=True)["pnl"]}
    res = {"n_total": N_TOTAL, "principal_cost_rt": PRINCIPAL, "data_end": str(end.date()), "hyp": {}}
    for h, fn in FN.items():
        r = {}
        for ck, cost in (("principal", PRINCIPAL[h]), ("c014", 0.0014), ("x2", 2 * PRINCIPAL[h])):
            L.COST = cost
            rows = []
            for p in GRID[h]:
                tf = fn(D, p)
                rows.append({"params": [p], "_full": tf, "_t": tf[tf["t_in"] < L.OOS_START].reset_index(drop=True)})
            ds_ = [daily(x["_t"]) for x in rows]
            sh = [L.sharpe(d) for d in ds_]
            j = int(np.argmax(sh))
            best, d = rows[j], ds_[j]
            rc = {"best": best["params"], "grid_sharpes": [round(s, 3) for s in sh], "is": stats(best["_t"], d),
                  "grid_is": [stats(x["_t"], dd) for x, dd in zip(rows, ds_)]}
            if ck == "principal":
                wt, segs = R4B.walk_forward(rows, R5.IS_END + pd.Timedelta("1D"))
                wd = L.daily_series(wt, start=R5.WF_START, end=R5.IS_END)
                rc["wf"] = {"sharpe": round(L.sharpe(wd), 3), "pnl_pct": round(float(wd.sum() * 100), 2),
                            "segs": [s["params"] for s in segs]}
                rc["dsr_v2"] = VD.dsr(d, N_TOTAL)
                rc["corr"] = {k: corr(d, o) for k, o in others.items()}
                bm = bull.reindex(d.index).fillna(False).astype(bool)
                rc["pnl_bull_pct"] = round(float(d[bm].sum() * 100), 2)
                rc["pnl_bear_pct"] = round(float(d[~bm].sum() * 100), 2)
                full = best["_full"]
                oos = full[full["t_in"] >= L.OOS_START]
                do = L.daily_series(oos, start=L.OOS_START, end=end)
                rc["oos"] = {"trades": int((oos["op"] == 1).sum()), "pnl_pct": round(float(do.sum() * 100), 2),
                             "sharpe": round(L.sharpe(do), 3)}
                last = full[(full["t_in"] >= end - pd.Timedelta("90D")) & (full["op"] == 1)]
                rc["ops_week_last90"] = round(len(last) / (90 / 7), 2)
                daily(full, end).to_csv(os.path.join(OUT, f"daily_8_{h}.csv"), header=["pnl"])
            r[ck] = rc
            print(h, ck, rc["is"], rc.get("wf"), rc.get("dsr_v2", {}).get("dsr"), flush=True)
        m, x2 = r["principal"], r["x2"]
        ok = {"trades>=100": m["is"]["trades"] >= 100, "pnl>0": m["is"]["pnl_pct"] > 0,
              "halves>0": m["is"]["h1_pnl"] > 0 and m["is"]["h2_pnl"] > 0,
              "wf>=0.5": m["wf"]["sharpe"] >= 0.5 and m["wf"]["pnl_pct"] > 0,
              "x2>=0": x2["is"]["pnl_pct"] >= 0,
              "dsr_v2>=0.50": m["dsr_v2"]["dsr"] >= 0.50,
              "ops_last90>=2": m["ops_week_last90"] >= 2,
              "corr<0.5": all(v is None or v < 0.5 for v in m["corr"].values())}
        r["checks"] = ok
        r["candidate_5_1"] = all(ok.values())
        res["hyp"][h] = r
    json.dump(res, open(os.path.join(OUT, "results_8.json"), "w"), indent=1, default=str)
    print(json.dumps({h: v["checks"] for h, v in res["hyp"].items()}, indent=1))


if __name__ == "__main__":
    try:
        main()
        open(os.path.join(OUT, "DONE_8"), "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
    except Exception:  # noqa: BLE001
        open(os.path.join(OUT, "DONE_8"), "w").write("FAIL\n" + traceback.format_exc())
        raise
