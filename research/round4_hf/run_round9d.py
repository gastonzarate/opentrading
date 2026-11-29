"""Ronda 9 (T-35): L15 Bianchi, Babiak y Dickerson (2022) — reversión diaria EW condicionada a volumen bajo (PREREG_9.md §L15).

    ~/.cache/opentrading_round4/venv/bin/python research/round4_hf/run_round9d.py

Salida: out/results_9d.json, out/daily_9_L15.csv, out/DONE_9d. Sin parámetros que elegir; m=24/36 y retraso 1 d solo robustez.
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

OUT = R9.OUT
CACHE = os.path.expanduser("~/.cache/opentrading_round5/allperps_daily.pkl")
N_TOTAL, N_RULES_RUN, N_REGISTRY = 517, 7, 18
EXCL = ("USDC", "BUSD", "TUSD", "FDUSD", "DAI", "USDP", "PAXG", "XAUT")


def load():
    d = pd.read_pickle(CACHE)
    C, V = d["close"].astype(float), d["qvol"].astype(float)
    C.index = pd.DatetimeIndex(C.index).as_unit("ns")
    V.index = C.index
    keep = [c for c in C.columns if c.endswith("USDT") and not c[:-4] in EXCL]
    C, V = C[keep], V[keep]
    Fs = pd.DataFrame({k: s.resample("1D").sum() for k, s in d["funding"].items() if len(s) and k in keep})
    Fs.index = pd.DatetimeIndex(Fs.index).as_unit("ns")
    return C, V, Fs.reindex(index=C.index, columns=keep).fillna(0.0)


def weights(C, V, m=30):
    R = C.pct_change(fill_method=None)
    lv = np.log(V.where(V > 0))
    v = (lv - np.log(V.shift(1).rolling(m, min_periods=m).mean())) / lv.shift(1).rolling(m, min_periods=m).std()
    ami = (R.abs() / V.where(V > 0)).replace([np.inf, -np.inf], np.nan)
    age = C.notna().cumsum()
    mon = ami.resample("MS").mean()               # media del mes
    W = pd.DataFrame(0.0, index=C.index, columns=C.columns)
    months = C.index.to_period("M")
    for t_i, t in enumerate(C.index):
        prev = (t.to_period("M") - 1).to_timestamp()
        if prev not in mon.index:
            continue
        a = mon.loc[prev]
        ok = (age.loc[t] >= 365) & R.loc[t].notna() & v.loc[t].notna() & a.notna()
        uni = a[ok].nsmallest(100).index
        if len(uni) < 9:
            continue
        r, vv = R.loc[t, uni], v.loc[t, uni]
        g = pd.qcut(r.rank(method="first"), 3, labels=False)
        L_, S_ = [], []
        for grp, out in ((0, L_), (2, S_)):
            sub = vv[g == grp]
            if len(sub) < 3:
                continue
            q = pd.qcut(sub.rank(method="first"), 3, labels=False)
            out.extend(sub[q == 0].index)
        if not L_ or not S_:
            continue
        W.loc[t, L_] = 0.5 / len(L_)
        W.loc[t, S_] = -0.5 / len(S_)
    return W


def run(C, V, Fs, W, cost_side, lag=0):
    W = W.shift(lag).fillna(0.0)
    R1 = C.pct_change(fill_method=None).shift(-1).fillna(0.0)   # retorno t → t+1
    F1 = Fs.shift(-1).fillna(0.0)
    # par deslistado: sin precio en t+1 → retorno 0 desde su último cierre (sale ahí)
    alive = C.shift(-1).notna()
    Wa = W.where(alive, 0.0)
    gross = (Wa * R1).sum(axis=1)
    fund = -(Wa * F1).sum(axis=1)
    turn = Wa.diff().abs().sum(axis=1)
    turn.iloc[0] = Wa.iloc[0].abs().sum()
    pnl = gross + fund - cost_side * turn
    pnl.index = pnl.index + pd.Timedelta("1D")           # PnL realizado el día t+1
    entries = ((Wa != 0) & (Wa.shift(1).fillna(0) == 0) | (np.sign(Wa) != np.sign(Wa.shift(1).fillna(0))) & (Wa != 0))
    ent = entries.sum(axis=1)
    ent.index = pnl.index
    return pnl, gross, fund, turn, ent


def stats(d, ent, g, f, tu):
    h1, h2 = d[d.index < R5.MID], d[d.index >= R5.MID]
    weeks = (d.index[-1] - d.index[0]).days / 7
    n = int(ent.sum())
    return {"entries": n, "ops_week": round(n / weeks, 1), "days_active": int((tu > 0).sum()),
            "turnover_day": round(float(tu.mean()), 3),
            "gross_pct_day": round(float(g.mean() * 100), 4), "funding_pct_day": round(float(f.mean() * 100), 4),
            "net_pct_day": round(float(d.mean() * 100), 4),
            "net_pct_per_entry": round(float(d.sum() / max(1, n) * 100), 4),
            "pnl_pct": round(float(d.sum() * 100), 2), "sharpe": round(L.sharpe(d), 3),
            "maxdd_pct": round(L.max_dd(d) * 100, 2),
            "h1_pnl": round(float(h1.sum() * 100), 2), "h2_pnl": round(float(h2.sum() * 100), 2)}


def main():
    C, V, Fs = load()
    end = C.index[-1]
    btc = C["BTCUSDT"]
    bull = (btc > btc.rolling(200).mean()).shift(1).fillna(False)
    others = {"e6": pd.read_csv(R4B.E6, index_col=0, parse_dates=True).iloc[:, 0],
              "X7": pd.read_csv(R9.X7, index_col=0, parse_dates=True)["pnl"],
              "R7c": pd.read_csv(R9.R7C, index_col=0, parse_dates=True)["pnl"],
              "F1": pd.read_csv(R9.F1, index_col=0, parse_dates=True)["pnl"]}
    W = weights(C, V, 30)
    res = {"n_vigente": N_TOTAL, "n_rules_run": N_RULES_RUN, "n_registry": N_REGISTRY, "data_end": str(end.date()), "hyp": {}}
    r = {}
    sel = lambda s: s[(s.index >= L.START) & (s.index <= R5.IS_END)]
    for ck, cs in (("c014", 0.0007), ("maker", 0.000375), ("x2", 0.0014)):
        pnl, g, f, tu, ent = run(C, V, Fs, W, cs)
        d, gi, fi, ti, ei = sel(pnl), sel(g.set_axis(pnl.index)), sel(f.set_axis(pnl.index)), sel(tu.set_axis(pnl.index)), sel(ent)
        rc = {"is": stats(d, ei, gi, fi, ti)}
        if ck == "c014":
            wd = d[d.index >= R5.WF_START]
            rc["wf"] = {"sharpe": round(L.sharpe(wd), 3), "pnl_pct": round(float(wd.sum() * 100), 2),
                        "note": "regla sin parámetros: WF 730/182 = misma regla en cada segmento OOS 2022→IS_END"}
            dd = d[d.index >= d.ne(0).idxmax()]
            rc["dsr_v2_n_vigente"] = R9.VD.dsr(dd, N_TOTAL)
            rc["dsr_v2_n_rules_run"] = R9.VD.dsr(dd, N_RULES_RUN)
            rc["dsr_v2_n_registry"] = R9.VD.dsr(dd, N_REGISTRY)
            rc["corr"] = {k: R9.corr(d, o) for k, o in others.items()}
            bm = bull.reindex(d.index).fillna(False).astype(bool)
            rc["bear"] = {"pnl_pct": round(float(d[~bm].sum() * 100), 2), "sharpe": round(L.sharpe(d[~bm]), 3),
                          "ops_week": round(float(ei[~bm].sum()) / max(1e-9, (~bm).sum() / 7), 1)}
            do = pnl[pnl.index > R5.IS_END]
            rc["oos"] = {"days": int(len(do)), "pnl_pct": round(float(do.sum() * 100), 2), "sharpe": round(L.sharpe(do), 3)}
            rc["ops_week_last90"] = round(float(ent[ent.index >= end - pd.Timedelta("90D")].sum()) / (90 / 7), 1)
            rob = {}
            for lab, Wr, lag in (("m24", weights(C, V, 24), 0), ("m36", weights(C, V, 36), 0), ("lag1", W, 1)):
                pr = sel(run(C, V, Fs, Wr, cs, lag)[0])
                rob[lab] = {"sharpe": round(L.sharpe(pr), 3), "pnl_pct": round(float(pr.sum() * 100), 2)}
            rc["robust"] = rob
            pnl[pnl.index >= L.START].to_csv(os.path.join(OUT, "daily_9_L15.csv"), header=["pnl"])
        r[ck] = rc
        print(ck, rc["is"], rc.get("wf"), flush=True)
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
    res["hyp"]["L15"] = r
    json.dump(res, open(os.path.join(OUT, "results_9d.json"), "w"), indent=1, default=str)
    print(json.dumps({"L15": [r["verdict"], ok, m["robust"], m["corr"], m["oos"], m["bear"], m["ops_week_last90"],
                              {k: m[k]["dsr"] for k in ("dsr_v2_n_vigente", "dsr_v2_n_rules_run", "dsr_v2_n_registry")}]},
                     indent=1, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
        open(os.path.join(OUT, "DONE_9d"), "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
    except Exception:  # noqa: BLE001
        open(os.path.join(OUT, "DONE_9d"), "w").write("FAIL\n" + traceback.format_exc())
        raise
