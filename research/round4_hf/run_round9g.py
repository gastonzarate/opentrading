"""Ronda 9 (T-35): L21 Cortese (2021), Ledger 6:58-80 — reversión de la barra de 2 h en BTC, Fig. 10 (PREREG_9.md §L21).

    ~/.cache/opentrading_round4/venv/bin/python research/round4_hf/run_round9g.py

Salida: out/results_9g.json, out/daily_9_L21.csv y out/DONE_9g. Sin parámetros que elegir; ±1 h y sin unir solo robustez.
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
N_TOTAL = 526
N_RULES_RUN = 15         # §2.2-bis: reglas corridas del registro con L21
N_REGISTRY = 25
RULES = {"L21": ("BTCUSDT", 0, True)}


def l21(k15, funding, h, merge=True):
    o = k15["open"]
    t0 = k15.index[0].normalize() + pd.Timedelta("1D") + pd.Timedelta(hours=h)
    ts = pd.date_range(t0, k15.index[-1] - pd.Timedelta("2h"), freq="2h")
    p = o.reindex(ts).to_numpy()
    R = p[1:] / p[:-1] - 1                  # retorno de la barra [ts[i], ts[i+1])
    z = np.zeros(len(ts))
    for i in range(1, len(ts) - 1):          # señal al cierre de la barra i-1, posición en [ts[i], ts[i+1])
        lag = R[i - 1]
        z[i] = 0 if (np.isnan(lag) or lag == 0 or np.isnan(R[i])) else -np.sign(lag)
    pos = {k: j for j, k in enumerate(k15.index)}
    sig = np.zeros(len(k15))
    hold = np.zeros(len(k15), dtype=int)
    i = 0
    while i < len(ts):
        if z[i] == 0:
            i += 1
            continue
        j = i
        if merge:
            while j + 1 < len(ts) and z[j + 1] == z[i]:
                j += 1
        b = pos.get(ts[i])
        if b is not None and b >= 1:
            sig[b - 1] = z[i]
            hold[b - 1] = 8 * (j - i + 1)
        i = j + 1
    if not merge:  # un RT por barra: trades_from_signals no solapa, así que se arman a mano en barras pares/impares
        ta = []
        for par in (0, 1):
            sg = np.zeros(len(k15)); hd = np.zeros(len(k15), dtype=int)
            for i in range(par, len(ts), 2):
                b = pos.get(ts[i])
                if z[i] != 0 and b is not None and b >= 1:
                    sg[b - 1] = z[i]; hd[b - 1] = 8
            ta.append(L.trades_from_signals(k15, sg, hd, funding))
        return pd.concat(ta).sort_values("t_in").reset_index(drop=True)
    return L.trades_from_signals(k15, sig, hold, funding)


def main():
    raw = L.load()
    btc_d = L.resample(raw["k15"]["BTCUSDT"], "1D")["close"]
    bull = (btc_d > btc_d.rolling(200).mean()).shift(1).fillna(False)
    others = {"e6": pd.read_csv(R4B.E6, index_col=0, parse_dates=True).iloc[:, 0],
              "X7": pd.read_csv(R9.X7, index_col=0, parse_dates=True)["pnl"],
              "R7c": pd.read_csv(R9.R7C, index_col=0, parse_dates=True)["pnl"],
              "F1": pd.read_csv(R9.F1, index_col=0, parse_dates=True)["pnl"]}
    res = {"n_vigente": N_TOTAL, "n_rules_run": N_RULES_RUN, "n_registry": N_REGISTRY, "hyp": {}}
    for hid, (sym, h, merge) in RULES.items():
        k15, fund = raw["k15"][sym], raw["funding"][sym]
        end = pd.Timestamp(k15.index[-1]).normalize() - pd.Timedelta("1D")
        res["data_end"] = str(end.date())
        r = {}
        for ck, cost in (("c014", 0.0014), ("maker", 0.00075), ("x2", 0.0028)):
            L.COST = cost
            full = l21(k15, fund, h)
            t = full[full["t_in"] < L.OOS_START].reset_index(drop=True)
            d = R9.daily(t)
            rc = {"is": R9.stats(t, d)}
            if ck == "c014":
                wd = d[d.index >= R5.WF_START]
                rc["wf"] = {"sharpe": round(L.sharpe(wd), 3), "pnl_pct": round(float(wd.sum() * 100), 2),
                            "note": "regla sin parámetros: WF 730/182 = misma regla en cada segmento OOS 2022→IS_END"}
                dd = d[d.index >= d.ne(0).idxmax()]
                rc["dsr_v2_n_vigente"] = R9.VD.dsr(dd, N_TOTAL)
                rc["dsr_v2_n_rules_run"] = R9.VD.dsr(dd, N_RULES_RUN)
                rc["dsr_v2_n_registry"] = R9.VD.dsr(dd, N_REGISTRY)
                rc["corr"] = {k: R9.corr(d, oo) for k, oo in others.items()}
                bm = bull.reindex(d.index).fillna(False).astype(bool)
                tb = t[~bull.reindex(pd.to_datetime(t["t_in"]).dt.normalize()).fillna(False).astype(bool).to_numpy()]
                rc["bear"] = {"pnl_pct": round(float(d[~bm].sum() * 100), 2), "trades": int(len(tb)),
                              "ops_week": round(len(tb) / max(1e-9, (~bm).sum() / 7), 2),
                              "net_pct_trade": round(float(tb["net"].mean() * 100), 4) if len(tb) else None}
                oos = full[full["t_in"] >= L.OOS_START]
                do = R9.daily(oos, start=L.OOS_START, end=end)
                rc["oos"] = {"trades": int(len(oos)), "pnl_pct": round(float(do.sum() * 100), 2),
                             "sharpe": round(L.sharpe(do), 3)}
                last = full[full["t_in"] >= end - pd.Timedelta("90D")]
                rc["ops_week_last90"] = round(len(last) / (90 / 7), 2)
                rob = {}
                for dh, mg in ((-1, True), (1, True), (0, False)):
                    tr = l21(k15, fund, (h + dh) % 24, mg)
                    tr = tr[tr["t_in"] < L.OOS_START]
                    dr = R9.daily(tr)
                    rob[f"h{dh:+d}" if mg else "sin_unir"] = {"sharpe": round(L.sharpe(dr), 3),
                                        "net_pct_trade": round(float(tr["net"].mean() * 100), 4)}
                rc["robust"] = rob
                R9.daily(full, end=end).to_csv(os.path.join(OUT, f"daily_9_{hid}.csv"), header=["pnl"])
            r[ck] = rc
            print(hid, ck, rc["is"], rc.get("wf"), flush=True)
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
        r["pass_2_2_bis"] = all(v for k, v in ok.items() if k != "dsr_v2>=0.50") and m["dsr_v2_n_rules_run"]["dsr"] >= 0.50
        refuted = m["wf"]["sharpe"] <= 0 or x2["is"]["pnl_pct"] < 0
        r["verdict"] = "edge" if r["candidate_5_1"] else ("refutada" if refuted else "débil")
        res["hyp"][hid] = r
    json.dump(res, open(os.path.join(OUT, "results_9g.json"), "w"), indent=1, default=str)
    print(json.dumps({h: [v["verdict"], v["checks"]] for h, v in res["hyp"].items()}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
        open(os.path.join(OUT, "DONE_9g"), "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
    except Exception:  # noqa: BLE001
        open(os.path.join(OUT, "DONE_9g"), "w").write("FAIL\n" + traceback.format_exc())
        raise
