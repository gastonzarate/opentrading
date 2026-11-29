"""Ronda 9 (T-35): L2a-e Wen, Bouri, Xu y Zhao (2022), NAJEF — timing horario ec. (8) (PREREG_9.md §L2).

    ~/.cache/opentrading_round4/venv/bin/python research/round4_hf/run_round9e.py

Salida: out/results_9e.json, out/daily_9_L2*.csv y out/DONE_9e. Sin parámetros que elegir; entrada +15 min solo robustez.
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
N_TOTAL = 522
N_RULES_RUN = 12         # §2.2-bis: L1a-c, L17, L18a-b, L15, L2a-e
N_REGISTRY = 18
RULES = {"L2a": (3, 5), "L2b": (3, 15), "L2c": (8, 22), "L2d": (12, 13), "L2e": (22, 23)}
WARMUP = 180


def l2(k15, funding, i_h, j_h, delay=0):
    o = k15["open"]
    days = pd.date_range(k15.index[0].normalize() + pd.Timedelta("1D"), k15.index[-1].normalize() - pd.Timedelta("1D"))
    def lr(k):  # r_k = log p_k - log p_{k-1}, p_0 = 00:00 GMT
        a = o.reindex(days + pd.Timedelta(hours=k)).to_numpy()
        b = o.reindex(days + pd.Timedelta(hours=k - 1)).to_numpy()
        return np.log(a / b)
    x, y = lr(i_h), lr(j_h)
    df = pd.DataFrame({"x": x, "y": y}, index=days)
    beta = pd.Series(np.nan, index=days)
    for m in pd.period_range(days[0], days[-1], freq="M"):
        ms = m.start_time
        past = df[df.index < ms].dropna()
        if len(past) < WARMUP:
            continue
        xc = past["x"] - past["x"].mean()
        b = float((xc * (past["y"] - past["y"].mean())).sum() / (xc ** 2).sum())
        beta[(days >= ms) & (days <= m.end_time)] = b
    s = beta * df["x"]
    z = np.where(s.isna() | df["y"].isna(), 0, np.where(s >= 0, 1, -1))
    pos = {k: n for n, k in enumerate(k15.index)}
    sig = np.zeros(len(k15))
    hold = np.zeros(len(k15), dtype=int)
    for d, zz in zip(days, z):
        if zz == 0:
            continue
        b = pos.get(d + pd.Timedelta(hours=j_h - 1) + pd.Timedelta(minutes=15 * delay))
        if b is not None and b >= 1:
            sig[b - 1] = zz
            hold[b - 1] = 4 - delay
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
    for hid, (ih, jh) in RULES.items():
        k15, fund = raw["k15"]["BTCUSDT"], raw["funding"]["BTCUSDT"]
        end = pd.Timestamp(k15.index[-1]).normalize() - pd.Timedelta("1D")
        res["data_end"] = str(end.date())
        r = {}
        for ck, cost in (("c014", 0.0014), ("maker", 0.00075), ("x2", 0.0028)):
            L.COST = cost
            full = l2(k15, fund, ih, jh)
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
                for dh in (1,):
                    tr = l2(k15, fund, ih, jh, delay=1)
                    tr = tr[tr["t_in"] < L.OOS_START]
                    dr = R9.daily(tr)
                    rob["entry+15m"] = {"sharpe": round(L.sharpe(dr), 3),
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
    json.dump(res, open(os.path.join(OUT, "results_9e.json"), "w"), indent=1, default=str)
    print(json.dumps({h: [v["verdict"], v["checks"]] for h, v in res["hyp"].items()}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
        open(os.path.join(OUT, "DONE_9e"), "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
    except Exception:  # noqa: BLE001
        open(os.path.join(OUT, "DONE_9e"), "w").write("FAIL\n" + traceback.format_exc())
        raise
