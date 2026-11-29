"""Ronda 9b (T-36): B1 Caporale y Plastun (2019), CESifo WP 7917 — S1 + S2 en BTC/ETH (PREREG_9b.md §B1).

    cd research/round4_hf && ~/.cache/opentrading_round4/venv/bin/python ../round9b_lit/run_9b_b1.py

Salida: research/round9b_lit/out/results_9b_b1.json, daily_9b_B1.csv y DONE_9b_b1. Sin parámetros que elegir.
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

OUT = os.path.join(HERE, "out")
N_TOTAL = 523          # 522 de T-35 + B1
N_REGISTRY = 32        # papers REGISTRY.md (18) + REGISTRY_9b.md (14)
N_PAIRS = 2
# (k, hora detección +, hora detección −, (lado relativo, hora de salida) día siguiente para +, para −)
SPEC = {"BTCUSDT": dict(k=2.0, det_pos=18, det_neg=16, nxt_pos=(-1, 16), nxt_neg=(+1, 11)),
        "ETHUSDT": dict(k=1.5, det_pos=12, det_neg=13, nxt_pos=(+1, 21), nxt_neg=(-1, 24))}


def b1(k15, funding, sp, n=30, shift_h=0, which=("S1", "S2")):
    o = k15["open"]
    idx = k15.index
    pos = {t: i for i, t in enumerate(idx)}
    days = pd.date_range(idx[0].normalize() + pd.Timedelta("1D"), idx[-1].normalize() - pd.Timedelta("1D"))
    p_open = o.reindex(days).to_numpy()
    p_close = o.reindex(days + pd.Timedelta("1D")).to_numpy()
    R = pd.Series(p_close / p_open - 1, index=days)
    mu = R.rolling(n, min_periods=n).mean().shift(1)
    sd = R.rolling(n, min_periods=n).std(ddof=1).shift(1)
    up, dn = mu + sp["k"] * sd, mu - sp["k"] * sd
    sig = np.zeros(len(idx))
    hold = np.zeros(len(idx), dtype=int)

    def put(t_entry, t_exit, side):
        e, x = pos.get(t_entry), pos.get(t_exit)
        if e is None or x is None or e < 1 or x <= e:
            return
        sig[e - 1] = side
        hold[e - 1] = x - e

    trades = []
    if "S1" in which:
        for d in days:
            if np.isnan(up[d]):
                continue
            cands = sorted([(sp["det_pos"] + shift_h, +1), (sp["det_neg"] + shift_h, -1)])
            for h, side in cands:
                ph = o.get(d + pd.Timedelta(hours=h))
                if ph is None or np.isnan(p_open[days.get_loc(d)]):
                    continue
                r = ph / p_open[days.get_loc(d)] - 1
                if (side > 0 and r > up[d]) or (side < 0 and r < dn[d]):
                    put(d + pd.Timedelta(hours=h), d + pd.Timedelta("1D"), side)
                    break
        t1 = L.trades_from_signals(k15, sig, hold, funding)
        t1["strat"] = "S1"
        trades.append(t1)
        sig[:] = 0
        hold[:] = 0
    if "S2" in which:
        flag = np.where(R > up, 1, np.where(R < dn, -1, 0))
        for d, f in zip(days, flag):
            if f == 0:
                continue
            rel, hx = sp["nxt_pos"] if f > 0 else sp["nxt_neg"]
            nd = d + pd.Timedelta("1D")
            put(nd, nd + pd.Timedelta(hours=min(24, hx + shift_h)), int(f * rel))
        t2 = L.trades_from_signals(k15, sig, hold, funding)
        t2["strat"] = "S2"
        trades.append(t2)
    return pd.concat(trades, ignore_index=True).sort_values("t_in").reset_index(drop=True)


def run_all(raw, **kw):
    ts = []
    for s, sp in SPEC.items():
        t = b1(raw["k15"][s], raw["funding"][s], sp, **kw)
        t["pair"] = s
        ts.append(t)
    return pd.concat(ts, ignore_index=True).sort_values("t_in").reset_index(drop=True)


def daily(t, start=L.START, end=None):
    return L.daily_series(t, n_pairs=N_PAIRS, start=start, end=end or R5.IS_END)


def main():
    os.makedirs(OUT, exist_ok=True)
    raw = L.load()
    btc_d = L.resample(raw["k15"]["BTCUSDT"], "1D")["close"]
    bull = (btc_d > btc_d.rolling(200).mean()).shift(1).fillna(False)
    end = pd.Timestamp(raw["k15"]["BTCUSDT"].index[-1]).normalize() - pd.Timedelta("1D")
    others = {"e6": pd.read_csv(R4B.E6, index_col=0, parse_dates=True).iloc[:, 0],
              "X7": pd.read_csv(R9.X7, index_col=0, parse_dates=True)["pnl"],
              "R7c": pd.read_csv(R9.R7C, index_col=0, parse_dates=True)["pnl"],
              "F1": pd.read_csv(R9.F1, index_col=0, parse_dates=True)["pnl"]}
    res = {"n_vigente": N_TOTAL, "n_registry": N_REGISTRY, "data_end": str(end.date()), "hyp": {}}
    r = {}
    for ck, cost in (("c014", 0.0014), ("maker", 0.00075), ("x2", 0.0028)):
        L.COST = cost
        full = run_all(raw)
        t = full[full["t_in"] < L.OOS_START].reset_index(drop=True)
        d = daily(t)
        rc = {"is": R9.stats(t, d)}
        if ck == "c014":
            wd = d[d.index >= R5.WF_START]
            rc["wf"] = {"sharpe": round(L.sharpe(wd), 3), "pnl_pct": round(float(wd.sum() * 100), 2),
                        "note": "regla sin parámetros estimados: WF 730/182 = misma regla en cada segmento 2022→IS_END"}
            dd = d[d.index >= d.ne(0).idxmax()]
            rc["dsr_v2_n_vigente"] = R9.VD.dsr(dd, N_TOTAL)
            rc["dsr_v2_n_registry"] = R9.VD.dsr(dd, N_REGISTRY)
            rc["corr"] = {k: R9.corr(d, oo) for k, oo in others.items()}
            bm = bull.reindex(d.index).fillna(False).astype(bool)
            tb = t[~bull.reindex(pd.to_datetime(t["t_in"]).dt.normalize()).fillna(False).astype(bool).to_numpy()]
            rc["bear"] = {"pnl_pct": round(float(d[~bm].sum() * 100), 2), "trades": int(len(tb)),
                          "ops_week": round(len(tb) / max(1e-9, (~bm).sum() / 7), 2),
                          "net_pct_trade": round(float(tb["net"].mean() * 100), 4) if len(tb) else None}
            rc["pnl_bull_pct"] = round(float(d[bm].sum() * 100), 2)
            rc["by_strat"] = {s: {"trades": int((t["strat"] == s).sum()),
                                  "net_pct_trade": round(float(t.loc[t["strat"] == s, "net"].mean() * 100), 4),
                                  "sharpe": round(L.sharpe(daily(t[t["strat"] == s])), 3)} for s in ("S1", "S2")}
            rc["by_pair"] = {p: {"trades": int((t["pair"] == p).sum()),
                                 "net_pct_trade": round(float(t.loc[t["pair"] == p, "net"].mean() * 100), 4)}
                             for p in SPEC}
            oos = full[full["t_in"] >= L.OOS_START]
            do = daily(oos, start=L.OOS_START, end=end)
            rc["oos"] = {"trades": int(len(oos)), "pnl_pct": round(float(do.sum() * 100), 2), "sharpe": round(L.sharpe(do), 3)}
            last = full[full["t_in"] >= end - pd.Timedelta("90D")]
            rc["ops_week_last90"] = round(len(last) / (90 / 7), 2)
            rob = {}
            for lab, kw in (("n=24", {"n": 24}), ("n=36", {"n": 36}), ("hora+1h", {"shift_h": 1})):
                tr = run_all(raw, **kw)
                tr = tr[tr["t_in"] < L.OOS_START]
                rob[lab] = {"sharpe": round(L.sharpe(daily(tr)), 3), "net_pct_trade": round(float(tr["net"].mean() * 100), 4),
                            "trades": int(len(tr))}
            rc["robust"] = rob
            daily(full, end=end).to_csv(os.path.join(OUT, "daily_9b_B1.csv"), header=["pnl"])
        r[ck] = rc
        print("B1", ck, rc["is"], rc.get("wf"), flush=True)
    m, x2 = r["c014"], r["x2"]
    ok = {"trades>=100": m["is"]["trades"] >= 100, "pnl>0": m["is"]["pnl_pct"] > 0,
          "halves>0": m["is"]["h1_pnl"] > 0 and m["is"]["h2_pnl"] > 0,
          "wf>=0.5": m["wf"]["sharpe"] >= 0.5 and m["wf"]["pnl_pct"] > 0,
          "x2>=0": x2["is"]["pnl_pct"] >= 0,
          "dsr_v2>=0.50": m["dsr_v2_n_vigente"]["dsr"] >= 0.50,
          "ops_last90>=2": m["ops_week_last90"] >= 2,
          "corr<0.5": all(v is None or v < 0.5 for v in m["corr"].values())}
    r["checks"] = ok
    r["candidate_5_1"] = all(ok.values())
    r["pass_2_2_bis"] = all(v for k, v in ok.items() if k != "dsr_v2>=0.50") and m["dsr_v2_n_registry"]["dsr"] >= 0.50
    refuted = m["wf"]["sharpe"] <= 0 or x2["is"]["pnl_pct"] < 0
    r["verdict"] = "edge" if r["candidate_5_1"] else ("refutada" if refuted else "débil")
    res["hyp"]["B1"] = r
    json.dump(res, open(os.path.join(OUT, "results_9b_b1.json"), "w"), indent=1, default=str)
    print(json.dumps({"verdict": r["verdict"], "checks": ok, "2.2bis": r["pass_2_2_bis"]}, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
        open(os.path.join(OUT, "DONE_9b_b1"), "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
    except Exception:  # noqa: BLE001
        os.makedirs(OUT, exist_ok=True)
        open(os.path.join(OUT, "DONE_9b_b1"), "w").write("FAIL\n" + traceback.format_exc())
        raise
