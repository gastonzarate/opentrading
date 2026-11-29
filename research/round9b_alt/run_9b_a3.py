"""Ronda 9b (T-37): A3 flujos diarios de ETF spot BTC (Farside) → BTCUSDT (round9b_alt/PREREG_9b.md §A3).

    cd research/round4_hf && ~/.cache/opentrading_round4/venv/bin/python ../round9b_alt/run_9b_a3.py

Salida: research/round9b_alt/out/results_9b_a3.json, daily_9b_A3.csv y DONE_9b_a3. Un valor por parámetro (±US$100 M, 24 h).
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
N_TOTAL = 531          # vigente 529 (memory n-vigente-dsr) + A2 + A3; el json de este run se calculó con 526 (DSR 0,006 → 0,005 con 531)
N_REGISTRY = 32
N_PAIRS = 1
DATA = os.path.expanduser("~/.cache/opentrading_round9b_alt/data")
CB = {"BTCUSDT": None}


def a3(k15, funding, flows, thr=100.0, hold=96):
    # flujo del día t (fecha EE.UU.) público a las 00:00 UTC de t+1; entrada en la apertura de la vela
    # de las 13:30 UTC de t+1 => señal en la vela que abre 13:15 (cierra 13:30). Salida `hold` velas después.
    side = np.where(flows >= thr, 1, np.where(flows <= -thr, -1, 0))
    dec = pd.Series(side, index=flows.index + pd.Timedelta("1D") + pd.Timedelta("13h15min"))
    dec = dec[dec != 0]
    sig = pd.Series(0, index=k15.index)
    common = dec.index.intersection(k15.index)
    sig.loc[common] = dec.loc[common].to_numpy()
    t = L.trades_from_signals(k15, sig.to_numpy(), hold, funding)
    t["strat"] = "A3"
    return t


def run_all(raw, **kw):
    fl = pd.read_csv(os.path.join(DATA, "farside_btc.csv"), index_col=0, parse_dates=True)["total"].dropna()
    t = a3(raw["k15"]["BTCUSDT"], raw["funding"]["BTCUSDT"], fl, **kw)
    t["pair"] = "BTCUSDT"
    return t.sort_values("t_in").reset_index(drop=True)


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
        act = d[d.index >= pd.Timestamp("2024-01-12")]
        mid = act.index[len(act) // 2]
        rc["halves_active"] = {"mid": str(mid.date()), "h1_pnl": round(float(act[act.index < mid].sum() * 100), 2), "h2_pnl": round(float(act[act.index >= mid].sum() * 100), 2)}
        rc["is"]["ops_week_active"] = round(len(t) / (len(act) / 7), 2)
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
            rc["by_pair"] = {p: {"trades": int((t["pair"] == p).sum()),
                                 "net_pct_trade": round(float(t.loc[t["pair"] == p, "net"].mean() * 100), 4)}
                             for p in CB}
            oos = full[full["t_in"] >= L.OOS_START]
            do = daily(oos, start=L.OOS_START, end=end)
            rc["oos"] = {"trades": int(len(oos)), "pnl_pct": round(float(do.sum() * 100), 2), "sharpe": round(L.sharpe(do), 3)}
            last = full[full["t_in"] >= end - pd.Timedelta("90D")]
            rc["ops_week_last90"] = round(len(last) / (90 / 7), 2)
            rob = {}
            for lab, kw in (("thr=80", {"thr": 80.0}), ("thr=120", {"thr": 120.0}), ("hold=77", {"hold": 77}), ("hold=115", {"hold": 115})):
                tr = run_all(raw, **kw)
                tr = tr[tr["t_in"] < L.OOS_START]
                rob[lab] = {"sharpe": round(L.sharpe(daily(tr)), 3), "net_pct_trade": round(float(tr["net"].mean() * 100), 4),
                            "trades": int(len(tr))}
            rc["robust"] = rob
            daily(full, end=end).to_csv(os.path.join(OUT, "daily_9b_A3.csv"), header=["pnl"])
        r[ck] = rc
        print("A3", ck, rc["is"], rc.get("wf"), flush=True)
    m, x2 = r["c014"], r["x2"]
    ok = {"trades>=100": m["is"]["trades"] >= 100, "pnl>0": m["is"]["pnl_pct"] > 0,
          "halves>0": m["halves_active"]["h1_pnl"] > 0 and m["halves_active"]["h2_pnl"] > 0,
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
    res["hyp"]["A3"] = r
    json.dump(res, open(os.path.join(OUT, "results_9b_a3.json"), "w"), indent=1, default=str)
    print(json.dumps({"verdict": r["verdict"], "checks": ok, "2.2bis": r["pass_2_2_bis"]}, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
        open(os.path.join(OUT, "DONE_9b_a3"), "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
    except Exception:  # noqa: BLE001
        os.makedirs(OUT, exist_ok=True)
        open(os.path.join(OUT, "DONE_9b_a3"), "w").write("FAIL\n" + traceback.format_exc())
        raise
