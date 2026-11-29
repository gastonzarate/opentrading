"""Ronda 9 (T-39): L3 Zaremba et al. (2021) — reversión del último día, quintiles diarios, L3a VW / L3b EW (PREREG_9.md §L3).

    ~/.cache/opentrading_round4/venv/bin/python research/round4_hf/run_round9i.py

Salida: out/results_9i.json, out/daily_9_L3a.csv, out/daily_9_L3b.csv, out/DONE_9i. Sin parámetros; retraso 1 d solo robustez.
"""
import json
import os
import traceback

import numpy as np
import pandas as pd

import hf_lib as L
import run_round4b as R4B
import run_round5hf as R5
import run_round9 as R9
import run_round9f as R9F
import run_round9h as R9H

OUT = R9.OUT
N_TOTAL, N_RULES_RUN, N_REGISTRY = 529, 18, 25


def daily_mcap(C, MC):
    S = MC.reindex(C.index).ffill(limit=6)
    Cs = C.loc[C.index.isin(MC.index)].reindex(C.index).ffill(limit=6)
    return S * C / Cs


def weights(C, mcd, vw):
    lr = np.log(C).diff().clip(-2.0, 2.0)          # LRET al cierre de t = ln P_t − ln P_{t−1}; predice t → t+1
    hist = C.notna().cumsum() >= 140
    W = pd.DataFrame(0.0, index=C.index, columns=C.columns)
    for t in C.index:
        ok = lr.loc[t].notna() & mcd.loc[t].notna() & hist.loc[t] & (C.loc[t] > 0)
        if ok.sum() < 20:
            continue
        q = pd.qcut(lr.loc[t][ok].rank(method="first"), 5, labels=False)
        for qq, sg in ((0, 0.5), (4, -0.5)):
            names = q[q == qq].index
            x = mcd.loc[t, names] if vw else pd.Series(1.0, index=names)
            W.loc[t, names] = sg * x / x.sum()
    return W


def evaluate(C, Fs, W, others, bull, end, tag):
    sel = lambda s: s[(s.index >= L.START) & (s.index <= R5.IS_END)]
    r = {}
    for ck, cs in (("c014", 0.0007), ("maker", 0.000375), ("x2", 0.0014)):
        pnl, g, f, tu, ent = R9F.run(C, None, Fs, W, cs)
        d = sel(pnl)
        gi, fi, ti = (sel(x.set_axis(pnl.index)) for x in (g, f, tu))
        rc = {"is": R9F.stats(d, sel(ent), gi, fi, ti)}
        if ck == "c014":
            wd = d[d.index >= R5.WF_START]
            rc["wf"] = {"sharpe": round(L.sharpe(wd), 3), "pnl_pct": round(float(wd.sum() * 100), 2)}
            dd = d[d.index >= d.ne(0).idxmax()]
            rc["dsr_v2_n_vigente"] = R9.VD.dsr(dd, N_TOTAL)
            rc["dsr_v2_n_rules_run"] = R9.VD.dsr(dd, N_RULES_RUN)
            rc["dsr_v2_n_registry"] = R9.VD.dsr(dd, N_REGISTRY)
            rc["corr"] = {k: R9.corr(d, o) for k, o in others.items()}
            bm = bull.reindex(d.index).fillna(False).astype(bool)
            ei = sel(ent)
            rc["bear"] = {"pnl_pct": round(float(d[~bm].sum() * 100), 2), "sharpe": round(L.sharpe(d[~bm]), 3),
                          "ops_week": round(float(ei[~bm].sum()) / max(1e-9, (~bm).sum() / 7), 1)}
            do = pnl[pnl.index > R5.IS_END]
            rc["oos"] = {"days": int(len(do)), "pnl_pct": round(float(do.sum() * 100), 2), "sharpe": round(L.sharpe(do), 3)}
            rc["ops_week_last90"] = round(float(ent[ent.index >= end - pd.Timedelta("90D")].sum()) / (90 / 7), 1)
            pr = sel(R9F.run(C, None, Fs, W, cs, 1)[0])
            rc["robust"] = {"lag1": {"sharpe": round(L.sharpe(pr), 3), "pnl_pct": round(float(pr.sum() * 100), 2)}}
            pnl[pnl.index >= L.START].to_csv(os.path.join(OUT, f"daily_9_{tag}.csv"), header=["pnl"])
        r[ck] = rc
        print(tag, ck, rc["is"], rc.get("wf"), flush=True)
    m, x2 = r["c014"], r["x2"]
    ok = {"trades>=100": m["is"]["entries"] >= 100, "pnl>0": m["is"]["pnl_pct"] > 0,
          "halves>0": m["is"]["h1_pnl"] > 0 and m["is"]["h2_pnl"] > 0,
          "wf>=0.5": m["wf"]["sharpe"] >= 0.5 and m["wf"]["pnl_pct"] > 0,
          "x2>=0": x2["is"]["pnl_pct"] >= 0,
          "dsr_v2>=0.50": m["dsr_v2_n_vigente"]["dsr"] >= 0.50,
          "ops_last90>=2": m["ops_week_last90"] >= 2,
          "corr<0.5": all(v is None or v < 0.5 for v in m["corr"].values())}
    r["checks"] = ok
    r["candidate_5_1"] = all(ok.values())
    r["pass_2_2_bis"] = all(v for k, v in ok.items() if k != "dsr_v2>=0.50") and m["dsr_v2_n_rules_run"]["dsr"] >= 0.50
    refuted = m["wf"]["sharpe"] <= 0 or x2["is"]["pnl_pct"] < 0
    r["verdict"] = "edge" if r["candidate_5_1"] else ("refutada" if refuted else "débil")
    return r


def main():
    C, V, Fs = R9F.load()
    MC, bad = R9H.load_mcap(C)
    mcd = daily_mcap(C, MC)
    end = C.index[-1]
    btc = C["BTCUSDT"]
    bull = (btc > btc.rolling(200).mean()).shift(1).fillna(False)
    others = {"e6": pd.read_csv(R4B.E6, index_col=0, parse_dates=True).iloc[:, 0],
              "X7": pd.read_csv(R9.X7, index_col=0, parse_dates=True)["pnl"],
              "R7c": pd.read_csv(R9.R7C, index_col=0, parse_dates=True)["pnl"],
              "F1": pd.read_csv(R9.F1, index_col=0, parse_dates=True)["pnl"],
              "L15": pd.read_csv(os.path.join(OUT, "daily_9_L15.csv"), index_col=0, parse_dates=True)["pnl"]
              if os.path.exists(os.path.join(OUT, "daily_9_L15.csv")) else pd.Series(dtype=float)}
    res = {"n_vigente": N_TOTAL, "n_rules_run": N_RULES_RUN, "n_registry": N_REGISTRY, "data_end": str(end.date()),
           "symbol_collisions_dropped": int(bad), "hyp": {}}
    for tag, vw in (("L3a", True), ("L3b", False)):
        W = weights(C, mcd, vw)
        res["hyp"][tag] = evaluate(C, Fs, W, others, bull, end, tag)
        res["hyp"][tag]["legs_mean"] = [round(float((W > 0).sum(axis=1)[W.abs().sum(axis=1) > 0].mean()), 1),
                                        round(float((W < 0).sum(axis=1)[W.abs().sum(axis=1) > 0].mean()), 1)]
    json.dump(res, open(os.path.join(OUT, "results_9i.json"), "w"), indent=1, default=str)
    for tag in ("L3a", "L3b"):
        r = res["hyp"][tag]; m = r["c014"]
        print(json.dumps({tag: [r["verdict"], r["checks"], m["robust"], m["corr"], m["oos"], m["bear"], m["ops_week_last90"],
                                {k: m[k]["dsr"] for k in ("dsr_v2_n_vigente", "dsr_v2_n_rules_run", "dsr_v2_n_registry")}]},
                         ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
        open(os.path.join(OUT, "DONE_9i"), "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
    except Exception:  # noqa: BLE001
        open(os.path.join(OUT, "DONE_9i"), "w").write("FAIL\n" + traceback.format_exc())
        raise
