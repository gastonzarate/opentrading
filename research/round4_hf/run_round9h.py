"""Ronda 9 (T-39): L6 Liu, Tsyvinski y Wu (2022) — momentum r_{3,0} quintiles VW Q5−Q1 semanal (PREREG_9.md §L6).

    ~/.cache/opentrading_round4/venv/bin/python research/round4_hf/run_round9h.py

Salida: out/results_9h.json, out/daily_9_L6.csv, out/DONE_9h. Sin parámetros; retraso 1 d y EW solo robustez.
"""
import glob
import json
import os
import re
import traceback

import numpy as np
import pandas as pd

import hf_lib as L
import run_round4b as R4B
import run_round5hf as R5
import run_round9 as R9
import run_round9f as R9F

OUT = R9.OUT
CMC = os.path.expanduser("~/.cache/opentrading_round9/cmc")
N_TOTAL, N_RULES_RUN, N_REGISTRY = 527, 16, 25
MULT = re.compile(r"^(1000000|10000|1000|1M)(?=[A-Z])")


def week_ends(idx):
    """Último día de cada semana del calendario del paper (52 semanas/año, la última con 8-9 días)."""
    ends = []
    for y in sorted(set(idx.year)):
        j1 = pd.Timestamp(f"{y}-01-01")
        for k in range(1, 52):
            ends.append(j1 + pd.Timedelta(days=7 * k - 1))
        ends.append(pd.Timestamp(f"{y}-12-31"))
    return pd.DatetimeIndex([e for e in ends if idx[0] <= e <= idx[-1]]).as_unit("ns")


def load_mcap(C):
    snaps = {}
    for f in sorted(glob.glob(os.path.join(CMC, "*.json"))):
        best = {}
        for sym, rank, mc, px, slug in json.load(open(f)):
            if sym not in best or rank < best[sym][0]:
                best[sym] = (rank, mc, px)
        snaps[pd.Timestamp(os.path.basename(f)[:8])] = best
    cols = {}
    for c in C.columns:
        base = c[:-4]
        m = MULT.match(base)
        mult = float(m.group(1).replace("1M", "1000000")) if m else 1.0
        cols[c] = (MULT.sub("", base), mult)
    sd = pd.DatetimeIndex(sorted(snaps)).as_unit("ns")
    MC = pd.DataFrame(np.nan, index=sd, columns=C.columns)
    bad = 0
    for t in sd:
        if t not in C.index:
            continue
        for c, (b, mult) in cols.items():
            v = snaps[t].get(b)
            p = C.at[t, c]
            if v is None or not np.isfinite(p) or v[1] is None or v[2] in (None, 0):
                continue
            ratio = (p / mult) / v[2]
            if not (0.5 <= ratio <= 2.0):
                bad += 1
                continue
            MC.at[t, c] = v[1]
    return MC, bad


def weights(C, MC, ew=False):
    we = week_ends(C.index)
    W = {}
    for i in range(3, len(we)):
        t, t3 = we[i], we[i - 3]
        snap = MC.index[MC.index <= t]
        if not len(snap):
            continue
        s = snap[-1]
        mc = MC.loc[s] * (C.loc[t] / C.loc[s])
        r3 = C.loc[t] / C.loc[t3] - 1
        ok = mc.notna() & r3.notna() & (mc >= 1e6)
        if ok.sum() < 20:
            continue
        mcw = mc[ok].clip(mc[ok].quantile(0.01), mc[ok].quantile(0.99))
        q = pd.qcut(r3[ok].rank(method="first"), 5, labels=False)
        w = pd.Series(0.0, index=C.columns)
        for qq, sg in ((4, 0.5), (0, -0.5)):
            names = q[q == qq].index
            x = pd.Series(1.0, index=names) if ew else mcw[names]
            w[names] = sg * x / x.sum()
        W[t] = w
    return pd.DataFrame(W).T


def run(C, Fs, Wk, cost_side, lag=0):
    """Pesos fijados al cierre de t (fin de semana de formación, + lag días), sin rebalancear hasta el próximo."""
    idx = C.index
    starts = [idx[idx.get_indexer([t])[0] + lag] for t in Wk.index if idx.get_indexer([t])[0] + lag < len(idx)]
    Wk = Wk.iloc[:len(starts)].set_axis(pd.DatetimeIndex(starts))
    P = C.ffill()
    alive = C.notna()
    pnl = pd.Series(0.0, index=idx); gross = pnl.copy(); fund = pnl.copy(); turn = pnl.copy(); ent = pnl.copy()
    cur = pd.Series(0.0, index=C.columns)    # exposición derivada (fracción del capital inicial de la semana)
    prev_sign = pd.Series(0.0, index=C.columns)
    nxt = dict(zip(Wk.index, range(len(Wk))))
    for k in range(len(idx) - 1):
        t, t1 = idx[k], idx[k + 1]
        if t in nxt:
            w = Wk.iloc[nxt[t]].reindex(C.columns).fillna(0.0)
            w = w.where(alive.loc[t], 0.0)
            turn[t1] = (w - cur).abs().sum()
            sg = np.sign(w)
            ent[t1] = float(((sg != 0) & (sg != prev_sign)).sum())
            prev_sign = sg
            cur = w.copy()
        r = (P.loc[t1] / P.loc[t] - 1).where(alive.loc[t1], 0.0).fillna(0.0)
        gross[t1] = (cur * r).sum()
        fund[t1] = -(cur * Fs.loc[t1]).sum()
        pnl[t1] = gross[t1] + fund[t1] - cost_side * turn[t1]
        cur = (cur * (1 + r)).where(alive.loc[t1], 0.0)
        # deslistado: sale en su último cierre (sin costo extra: ya no cotiza)
    return pnl, gross, fund, turn, ent


def main():
    C, V, Fs = R9F.load()
    MC, bad = load_mcap(C)
    end = C.index[-1]
    btc = C["BTCUSDT"]
    bull = (btc > btc.rolling(200).mean()).shift(1).fillna(False)
    others = {"e6": pd.read_csv(R4B.E6, index_col=0, parse_dates=True).iloc[:, 0],
              "X7": pd.read_csv(R9.X7, index_col=0, parse_dates=True)["pnl"],
              "R7c": pd.read_csv(R9.R7C, index_col=0, parse_dates=True)["pnl"],
              "F1": pd.read_csv(R9.F1, index_col=0, parse_dates=True)["pnl"]}
    Wk = weights(C, MC)
    nlong = (Wk > 0).sum(axis=1); nshort = (Wk < 0).sum(axis=1)
    res = {"n_vigente": N_TOTAL, "n_rules_run": N_RULES_RUN, "n_registry": N_REGISTRY, "data_end": str(end.date()),
           "cmc_snapshots": int(MC.notna().any(axis=1).sum()), "symbol_collisions_dropped": int(bad),
           "weeks_traded": int(len(Wk)), "first_week": str(Wk.index[0].date()),
           "legs_mean": [round(float(nlong.mean()), 1), round(float(nshort.mean()), 1)],
           "top_weight_mean": round(float(Wk.abs().max(axis=1).mean()), 3), "hyp": {}}
    sel = lambda s: s[(s.index >= L.START) & (s.index <= R5.IS_END)]
    r = {}
    for ck, cs in (("c014", 0.0007), ("maker", 0.000375), ("x2", 0.0014)):
        pnl, g, f, tu, ent = run(C, Fs, Wk, cs)
        d = sel(pnl)
        rc = {"is": R9F.stats(d, sel(ent), sel(g), sel(f), sel(tu))}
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
            ei = sel(ent)
            rc["bear"] = {"pnl_pct": round(float(d[~bm].sum() * 100), 2), "sharpe": round(L.sharpe(d[~bm]), 3),
                          "ops_week": round(float(ei[~bm].sum()) / max(1e-9, (~bm).sum() / 7), 1)}
            do = pnl[pnl.index > R5.IS_END]
            rc["oos"] = {"days": int(len(do)), "pnl_pct": round(float(do.sum() * 100), 2), "sharpe": round(L.sharpe(do), 3)}
            rc["ops_week_last90"] = round(float(ent[ent.index >= end - pd.Timedelta("90D")].sum()) / (90 / 7), 1)
            rob = {}
            for lab, Wr, lag in (("lag1", Wk, 1), ("ew", weights(C, MC, ew=True), 0)):
                pr = sel(run(C, Fs, Wr, cs, lag)[0])
                rob[lab] = {"sharpe": round(L.sharpe(pr), 3), "pnl_pct": round(float(pr.sum() * 100), 2)}
            rc["robust"] = rob
            pnl[pnl.index >= L.START].to_csv(os.path.join(OUT, "daily_9_L6.csv"), header=["pnl"])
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
    x7c = m["corr"].get("X7")
    r["x7_corr_ge_0_5"] = x7c is not None and abs(x7c) >= 0.5
    r["pass_2_2_bis"] = (not r["x7_corr_ge_0_5"]) and all(v for k, v in ok.items() if k != "dsr_v2>=0.50") \
        and m["dsr_v2_n_rules_run"]["dsr"] >= 0.50
    refuted = m["wf"]["sharpe"] <= 0 or x2["is"]["pnl_pct"] < 0
    r["verdict"] = "edge" if r["candidate_5_1"] else ("refutada" if refuted else "débil")
    res["hyp"]["L6"] = r
    json.dump(res, open(os.path.join(OUT, "results_9h.json"), "w"), indent=1, default=str)
    print(json.dumps({k: res[k] for k in res if k != "hyp"}, ensure_ascii=False))
    print(json.dumps({"L6": [r["verdict"], ok, m["robust"], m["corr"], m["oos"], m["bear"], m["ops_week_last90"],
                             {k: m[k]["dsr"] for k in ("dsr_v2_n_vigente", "dsr_v2_n_rules_run", "dsr_v2_n_registry")}]},
                     indent=1, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
        open(os.path.join(OUT, "DONE_9h"), "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
    except Exception:  # noqa: BLE001
        open(os.path.join(OUT, "DONE_9h"), "w").write("FAIL\n" + traceback.format_exc())
        raise
