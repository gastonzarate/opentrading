"""Ronda 5B (T-41): O1, O2, O3 con Coin Metrics Community (PREREG_5B.md). Un valor por parámetro.

    cd research/round4_hf && ~/.cache/opentrading_round4/venv/bin/python ../round5b_onchain/run_5b_cm.py

Salida: research/round5b_onchain/out/results_5b_cm.json, daily_5b_O{1,2,3}.csv y DONE_5b_cm.
"""
import json
import os
import sys
import traceback

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "round4_hf"))
import hf_lib as L  # noqa: E402
import run_round4b as R4B  # noqa: E402
import run_round5hf as R5  # noqa: E402
import run_round9 as R9  # noqa: E402
R9.F1 = R9.F1 if os.path.exists(R9.F1) else "/Users/gaston/.cache/opentrading_round9/wt/research/round4_hf/out/daily_8_F1.csv"
_R7C_ALT = "/Users/gaston/.cache/opentrading_round9b_alt/wt/research/round7/out/daily_R7c.csv"

OUT = os.path.join(HERE, "out")
N_BASE = 533           # vigente antes de la ronda (memory n-vigente-dsr); O1..O3 suman 1 cada una
N_REGISTRY = 8         # hipótesis de esta ronda
DATA = os.path.expanduser("~/.cache/opentrading_r5b/data")
PUB = pd.Timedelta("1D") + pd.Timedelta("5h45min")   # dato del día t → decisión en la vela que cierra 06:00 UTC de t+1
PAIRS = {"BTCUSDT": "btc", "ETHUSDT": "eth"}


def cm(asset):
    return pd.read_csv(os.path.join(DATA, f"cm_{asset}.csv"), index_col=0, parse_dates=True)


def zscore(x, win):
    m = x.rolling(win, min_periods=win).mean().shift(1)
    s = x.rolling(win, min_periods=win).std().shift(1)
    return (x - m) / s


def place(k15, daily_side):
    """Pone la decisión diaria en la vela 15m que cierra a las 06:00 UTC de t+1."""
    dec = pd.Series(daily_side.to_numpy(), index=daily_side.index + PUB)
    dec = dec[dec != 0]
    sig = pd.Series(0, index=k15.index)
    common = dec.index.intersection(k15.index)
    sig.loc[common] = dec.loc[common].to_numpy()
    return sig.to_numpy()


def netflow_z(asset, win):
    d = cm(asset)
    return zscore(d["FlowInExNtv"] - d["FlowOutExNtv"], win)


def o1(raw, thr=2.0, win=90, hold=95):
    out = []
    for p, a in PAIRS.items():
        z = netflow_z(a, win)
        side = pd.Series(np.where(z >= thr, -1, np.where(z <= -thr, 1, 0)), index=z.index)
        t = L.trades_from_signals(raw["k15"][p], place(raw["k15"][p], side), hold, raw["funding"][p])
        t["pair"] = p
        out.append(t)
    return pd.concat(out)


def o2(raw, w_long=30, w_short=7):
    out = []
    for p, a in PAIRS.items():
        d = cm(a)
        r = d["SplyExNtv"] / d["SplyCur"]
        dl, ds = r.diff(w_long), r.diff(w_short)
        side = pd.Series(np.where((dl < 0) & (ds < 0), 1, np.where((dl > 0) & (ds > 0), -1, 0)), index=r.index)
        k15 = raw["k15"][p]
        s = pd.Series(0, index=k15.index)
        dec = pd.Series(side.to_numpy(), index=side.index + PUB)
        common = dec.index.intersection(k15.index)
        s.loc[common] = dec.loc[common].to_numpy()
        # régimen: se marca solo el cambio de señal; hold = velas hasta el próximo cambio − 1 (sale en la vela del cambio)
        dpos = np.flatnonzero(s.index.isin(common))
        vals = s.to_numpy()[dpos]
        chg = np.r_[True, vals[1:] != vals[:-1]]
        cpos, cval = dpos[chg], vals[chg]
        sig = np.zeros(len(k15), dtype=int)
        holds = np.zeros(len(k15), dtype=int)
        for j, (c, v) in enumerate(zip(cpos, cval)):
            nxt = cpos[j + 1] if j + 1 < len(cpos) else len(k15) - 2
            if v != 0:
                sig[c], holds[c] = v, max(1, nxt - c - 1)
        t = L.trades_from_signals(k15, sig, holds, raw["funding"][p])
        t["pair"] = p
        out.append(t)
    return pd.concat(out)


def o3(raw, thr=2.0, win=90, hold=287):
    d = netflow_z("eth", win) - netflow_z("btc", win)
    side_eth = pd.Series(np.where(d >= thr, -1, np.where(d <= -thr, 1, 0)), index=d.index)
    out = []
    for p, sgn in (("ETHUSDT", 1), ("BTCUSDT", -1)):
        t = L.trades_from_signals(raw["k15"][p], place(raw["k15"][p], side_eth * sgn), hold, raw["funding"][p])
        t["pair"] = p
        out.append(t)
    return pd.concat(out)


HYP = {
    "O1": (o1, 2, (("thr=1.6", {"thr": 1.6}), ("thr=2.4", {"thr": 2.4}), ("win=72", {"win": 72}), ("win=108", {"win": 108}),
                   ("hold=76", {"hold": 76}), ("hold=114", {"hold": 114}))),
    "O2": (o2, 2, (("wl=24", {"w_long": 24}), ("wl=36", {"w_long": 36}), ("ws=6", {"w_short": 6}), ("ws=8", {"w_short": 8}))),
    "O3": (o3, 2, (("thr=1.6", {"thr": 1.6}), ("thr=2.4", {"thr": 2.4}), ("hold=230", {"hold": 230}), ("hold=344", {"hold": 344}))),
}


def evaluate(name, fn, n_pairs, rob, raw, others, bull, end, n_total):
    def run(**kw):
        return fn(raw, **kw).sort_values("t_in").reset_index(drop=True)

    def daily(t, start=L.START, e=None):
        return L.daily_series(t, n_pairs=n_pairs, start=start, end=e or R5.IS_END)

    r = {}
    for ck, cost in (("c014", 0.0014), ("maker", 0.00075), ("x2", 0.0028)):
        L.COST = cost
        full = run()
        t = full[full["t_in"] < L.OOS_START].reset_index(drop=True)
        d = daily(t)
        rc = {"is": R9.stats(t, d)}
        act = d[d.index >= d.ne(0).idxmax()]
        mid = act.index[len(act) // 2]
        rc["halves"] = {"mid": str(mid.date()), "h1_pnl": round(float(act[act.index < mid].sum() * 100), 2),
                        "h2_pnl": round(float(act[act.index >= mid].sum() * 100), 2)}
        if ck == "c014":
            wd = d[d.index >= R5.WF_START]
            rc["wf"] = {"sharpe": round(L.sharpe(wd), 3), "pnl_pct": round(float(wd.sum() * 100), 2),
                        "note": "regla sin parámetros estimados: WF 730/182 = misma regla en cada segmento 2022→IS_END"}
            rc["dsr_v2_n_vigente"] = R9.VD.dsr(act, n_total)
            rc["dsr_v2_n_registry"] = R9.VD.dsr(act, N_REGISTRY)
            rc["corr"] = {k: R9.corr(d, oo) for k, oo in others.items()}
            bm = bull.reindex(d.index).fillna(False).astype(bool)
            rc["pnl_bull_pct"] = round(float(d[bm].sum() * 100), 2)
            rc["pnl_bear_pct"] = round(float(d[~bm].sum() * 100), 2)
            rc["by_pair"] = {p: {"trades": int((t["pair"] == p).sum()),
                                 "net_pct_trade": round(float(t.loc[t["pair"] == p, "net"].mean() * 100), 4)}
                             for p in sorted(t["pair"].unique())}
            rc["by_side"] = {str(s): {"trades": int((t["side"] == s).sum()),
                                      "net_pct_trade": round(float(t.loc[t["side"] == s, "net"].mean() * 100), 4)}
                             for s in (-1, 1)}
            oos = full[full["t_in"] >= L.OOS_START]
            do = daily(oos, start=L.OOS_START, e=end)
            rc["oos"] = {"trades": int(len(oos)), "pnl_pct": round(float(do.sum() * 100), 2), "sharpe": round(L.sharpe(do), 3),
                         "net_pct_trade": round(float(oos["net"].mean() * 100), 4) if len(oos) else None}
            last = full[full["t_in"] >= end - pd.Timedelta("90D")]
            rc["ops_week_last90"] = round(len(last) / (90 / 7), 2)
            robd = {}
            for lab, kw in rob:
                tr = run(**kw)
                tr = tr[tr["t_in"] < L.OOS_START]
                robd[lab] = {"sharpe": round(L.sharpe(daily(tr)), 3), "net_pct_trade": round(float(tr["net"].mean() * 100), 4),
                             "trades": int(len(tr))}
            rc["robust"] = robd
            daily(full, e=end).to_csv(os.path.join(OUT, f"daily_5b_{name}.csv"), header=["pnl"])
        r[ck] = rc
        print(name, ck, rc["is"], rc.get("wf"), rc.get("oos"), flush=True)
    m, x2 = r["c014"], r["x2"]
    ok = {"trades>=100": m["is"]["trades"] >= 100, "pnl>0": m["is"]["pnl_pct"] > 0,
          "halves>0": m["halves"]["h1_pnl"] > 0 and m["halves"]["h2_pnl"] > 0,
          "wf>=0.5": m["wf"]["sharpe"] >= 0.5 and m["wf"]["pnl_pct"] > 0,
          "x2>=0": x2["is"]["pnl_pct"] >= 0,
          "dsr_v2>=0.50": m["dsr_v2_n_vigente"]["dsr"] >= 0.50,
          "ops_last90>=2": m["ops_week_last90"] >= 2,
          "corr<0.5": all(v is None or abs(v) < 0.5 for v in m["corr"].values())}
    r["checks"] = ok
    r["candidate_5_1"] = all(ok.values())
    refuted = m["wf"]["sharpe"] <= 0 or x2["is"]["pnl_pct"] < 0
    r["verdict"] = "edge" if r["candidate_5_1"] else ("refutada" if refuted else "débil")
    return r


def main():
    os.makedirs(OUT, exist_ok=True)
    raw = L.load()
    btc_d = L.resample(raw["k15"]["BTCUSDT"], "1D")["close"]
    bull = (btc_d > btc_d.rolling(200).mean()).shift(1).fillna(False)
    end = pd.Timestamp(raw["k15"]["BTCUSDT"].index[-1]).normalize() - pd.Timedelta("1D")
    r7c = R9.R7C if os.path.exists(R9.R7C) else _R7C_ALT
    others = {"e6": pd.read_csv(R4B.E6, index_col=0, parse_dates=True).iloc[:, 0],
              "X7": pd.read_csv(R9.X7, index_col=0, parse_dates=True)["pnl"],
              "R7c": pd.read_csv(r7c, index_col=0, parse_dates=True)["pnl"],
              "F1": pd.read_csv(R9.F1, index_col=0, parse_dates=True)["pnl"]}
    res = {"n_base": N_BASE, "n_registry": N_REGISTRY, "data_end": str(end.date()), "hyp": {}}
    for k, (name, (fn, n_pairs, rob)) in enumerate(HYP.items(), start=1):
        res["hyp"][name] = evaluate(name, fn, n_pairs, rob, raw, others, bull, end, N_BASE + k)
        res["hyp"][name]["n_vigente_usado"] = N_BASE + k
        json.dump(res, open(os.path.join(OUT, "results_5b_cm.json"), "w"), indent=1, default=str)
        print(name, res["hyp"][name]["verdict"], res["hyp"][name]["checks"], flush=True)


if __name__ == "__main__":
    try:
        main()
        open(os.path.join(OUT, "DONE_5b_cm"), "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
    except Exception:  # noqa: BLE001
        os.makedirs(OUT, exist_ok=True)
        open(os.path.join(OUT, "DONE_5b_cm"), "w").write("FAIL\n" + traceback.format_exc())
        raise
