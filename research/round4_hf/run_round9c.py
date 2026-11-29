"""Ronda 9 (T-35): L18a-b Wu y Pinsky (2026), JRFM 19(9):692 — sesiones de 12 h (PREREG_9.md §L18).

    ~/.cache/opentrading_round4/venv/bin/python research/round4_hf/run_round9c.py

Salida: out/results_9c.json, out/daily_9_L18*.csv y out/DONE_9c. Sin parámetros que elegir; h±1 solo robustez.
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
N_TOTAL = 516
N_RULES_RUN = 6          # §2.2-bis: L1a-c, L17, L18a, L18b
N_REGISTRY = 18
RULES = {"L18a": ("BTCUSDT", 8, ("rev", "rev")), "L18b": ("ETHUSDT", 5, ("long", "rev"))}


def l18(k15, funding, h, rules):
    o = k15["open"]
    start = k15.index[0].normalize() + pd.Timedelta("2D")
    # inicios de sesión cada 12 h: noche empieza en h+12 (día t−1), día en h (día t)
    t0 = start + pd.Timedelta(hours=(h + 12) % 24) - (pd.Timedelta("1D") if h + 12 >= 24 else pd.Timedelta(0))
    starts = pd.date_range(t0, k15.index[-1] - pd.Timedelta("12h"), freq="12h")
    p0 = o.reindex(starts).to_numpy()
    p1 = o.reindex(starts + pd.Timedelta("12h")).to_numpy()
    R = p1 / p0 - 1
    is_night = ((starts.hour - h) % 24) == 12
    z = np.zeros(len(starts))
    for i in range(2, len(starts)):
        rule = rules[0] if is_night[i] else rules[1]
        lag = R[i - 2]                      # misma sesión del día anterior
        if rule == "long":
            z[i] = 1
        elif np.isnan(lag) or lag == 0 or np.isnan(R[i]):
            z[i] = 0
        else:
            z[i] = -np.sign(lag)
    # unir sesiones consecutivas del mismo signo en una posición
    pos = {k: i for i, k in enumerate(k15.index)}
    sig = np.zeros(len(k15))
    hold = np.zeros(len(k15), dtype=int)
    i = 0
    while i < len(starts):
        if z[i] == 0 or np.isnan(R[i]):
            i += 1
            continue
        j = i
        while j + 1 < len(starts) and z[j + 1] == z[i] and not np.isnan(R[j + 1]):
            j += 1
        b = pos.get(starts[i])
        if b is not None and b >= 1:
            sig[b - 1] = z[i]
            hold[b - 1] = 48 * (j - i + 1)
        i = j + 1
    t = L.trades_from_signals(k15, sig, hold, funding)
    return t


def main():
    raw = L.load()
    btc_d = L.resample(raw["k15"]["BTCUSDT"], "1D")["close"]
    bull = (btc_d > btc_d.rolling(200).mean()).shift(1).fillna(False)
    others = {"e6": pd.read_csv(R4B.E6, index_col=0, parse_dates=True).iloc[:, 0],
              "X7": pd.read_csv(R9.X7, index_col=0, parse_dates=True)["pnl"],
              "R7c": pd.read_csv(R9.R7C, index_col=0, parse_dates=True)["pnl"],
              "F1": pd.read_csv(R9.F1, index_col=0, parse_dates=True)["pnl"]}
    res = {"n_vigente": N_TOTAL, "n_rules_run": N_RULES_RUN, "n_registry": N_REGISTRY, "hyp": {}}
    for hid, (sym, h, rules) in RULES.items():
        k15, fund = raw["k15"][sym], raw["funding"][sym]
        end = pd.Timestamp(k15.index[-1]).normalize() - pd.Timedelta("1D")
        res["data_end"] = str(end.date())
        r = {}
        for ck, cost in (("c014", 0.0014), ("maker", 0.00075), ("x2", 0.0028)):
            L.COST = cost
            full = l18(k15, fund, h, rules)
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
                for dh in (-1, 1):
                    tr = l18(k15, fund, (h + dh) % 24, rules)
                    tr = tr[tr["t_in"] < L.OOS_START]
                    dr = R9.daily(tr)
                    rob[f"h{dh:+d}"] = {"sharpe": round(L.sharpe(dr), 3),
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
    json.dump(res, open(os.path.join(OUT, "results_9c.json"), "w"), indent=1, default=str)
    print(json.dumps({h: [v["verdict"], v["checks"]] for h, v in res["hyp"].items()}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
        open(os.path.join(OUT, "DONE_9c"), "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
    except Exception:  # noqa: BLE001
        open(os.path.join(OUT, "DONE_9c"), "w").write("FAIL\n" + traceback.format_exc())
        raise
