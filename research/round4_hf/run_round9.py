"""Ronda 9 (T-35): réplicas literales de papers (PREREG_9.md). Por ahora L1a-c Shen, Urquhart y Wang (2022).

    ~/.cache/opentrading_round4/venv/bin/python research/round4_hf/run_round9.py

Salida: out/results_9.json, out/daily_9_<id>.csv y out/DONE_9 (también si falla).
Sin parámetros que elegir: cada regla se juzga por separado; ±30 min solo como robustez.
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
N_PREV = 510
RULES = ("L1a", "L1b", "L1c")
N_TOTAL = N_PREV + len(RULES)          # N vigente
N_REGISTRY = 16                         # §2.2-bis: papers del registro (cota conservadora; reglas corridas = 3)
X7 = "/Users/gaston/Documents/Code/opentrading/research/validation/out/x7_repro_daily_univ.csv"
R7C = "/Users/gaston/orca/workspaces/opentrading/round7/research/round7/out/daily_R7c.csv"
F1 = os.path.join(OUT, "daily_8_F1.csv")

_spec = importlib.util.spec_from_file_location(
    "vdsr", "/Users/gaston/Documents/Code/opentrading/research/validation/dsr.py")
VD = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(VD)


def l1(k15, funding, rule, open_utc="14:30", close_utc="22:00"):
    """Señal decidida con el precio a (cierre−30 min); posición (cierre−30) → cierre. Precios = open de la vela 15m
    que empieza en esa hora (= close de la anterior)."""
    o = k15["open"]
    op = pd.Timedelta(open_utc + ":00")
    cl = pd.Timedelta(close_utc + ":00")
    days = pd.date_range(k15.index[0].normalize() + pd.Timedelta("1D"), k15.index[-1].normalize(), freq="D")
    t_close = days + cl
    p_prev_close = o.reindex(t_close - pd.Timedelta("1D")).to_numpy()
    p_open30 = o.reindex(days + op + pd.Timedelta("30min")).to_numpy()
    p_m60 = o.reindex(t_close - pd.Timedelta("60min")).to_numpy()
    p_m30 = o.reindex(t_close - pd.Timedelta("30min")).to_numpy()
    r_on = p_open30 / p_prev_close - 1
    r_sl = p_m30 / p_m60 - 1
    if rule == "L1a":
        s = np.where(r_on > 0, 1, -1)
    elif rule == "L1b":
        s = np.where(r_sl < 0, 1, -1)
    else:
        s = np.where((r_on > 0) & (r_sl < 0), 1, np.where((r_on <= 0) & (r_sl >= 0), -1, 0))
    s = np.where(np.isnan(r_on) | np.isnan(r_sl), 0, s)
    # barra de señal = la vela 15m que termina en cierre−30 → entrada open de cierre−30, salida open de cierre (hold 2)
    sig = pd.Series(0, index=k15.index)
    t_sig = pd.DatetimeIndex(t_close - pd.Timedelta("45min"))
    ok = t_sig.isin(k15.index) & pd.DatetimeIndex(t_close).isin(k15.index)
    sig.loc[t_sig[ok]] = s[ok]
    t = L.trades_from_signals(k15, sig.to_numpy(), 2, funding)
    t["op"] = 1
    return t


def daily(t, start=L.START, end=None):
    return L.daily_series(t, n_pairs=1, start=start, end=end or R5.IS_END)


def stats(t, d):
    h1, h2 = d[d.index < R5.MID], d[d.index >= R5.MID]
    weeks = (d.index[-1] - d.index[0]).days / 7
    return {"trades": int(len(t)), "ops_week": round(len(t) / weeks, 2),
            "net_pct_trade": round(float(t["net"].mean() * 100), 4) if len(t) else None,
            "gross_pct_trade": round(float(t["gross"].mean() * 100), 4) if len(t) else None,
            "funding_sum": round(float(t["funding"].abs().sum()), 6),
            "win": round(float((t["net"] > 0).mean()), 3) if len(t) else None,
            "pnl_pct": round(float(d.sum() * 100), 2), "sharpe": round(L.sharpe(d), 3),
            "maxdd_pct": round(L.max_dd(d) * 100, 2),
            "h1_pnl": round(float(h1.sum() * 100), 2), "h2_pnl": round(float(h2.sum() * 100), 2)}


def corr(d, o):
    o = o.reindex(d.index).fillna(0)
    m = (d != 0) | (o != 0)
    return round(float(d[m].corr(o[m])), 3) if m.sum() > 30 else None


def main():
    raw = L.load()
    k15, fund = raw["k15"]["BTCUSDT"], raw["funding"]["BTCUSDT"]
    btc_d = L.resample(k15, "1D")["close"]
    bull = (btc_d > btc_d.rolling(200).mean()).shift(1).fillna(False)
    end = pd.Timestamp(k15.index[-1]).normalize() - pd.Timedelta("1D")
    others = {"e6": pd.read_csv(R4B.E6, index_col=0, parse_dates=True).iloc[:, 0],
              "X7": pd.read_csv(X7, index_col=0, parse_dates=True)["pnl"],
              "R7c": pd.read_csv(R7C, index_col=0, parse_dates=True)["pnl"],
              "F1": pd.read_csv(F1, index_col=0, parse_dates=True)["pnl"]}
    res = {"n_vigente": N_TOTAL, "n_registry": N_REGISTRY, "data_end": str(end.date()), "hyp": {}}
    for h in RULES:
        r = {}
        for ck, cost in (("c014", 0.0014), ("maker", 0.00075), ("x2", 0.0028)):
            L.COST = cost
            full = l1(k15, fund, h)
            t = full[full["t_in"] < L.OOS_START].reset_index(drop=True)
            d = daily(t)
            rc = {"is": stats(t, d)}
            if ck == "c014":
                wd = d[d.index >= R5.WF_START]
                rc["wf"] = {"sharpe": round(L.sharpe(wd), 3), "pnl_pct": round(float(wd.sum() * 100), 2),
                            "note": "regla sin parámetros: WF 730/182 = misma regla en cada segmento OOS 2022→IS_END"}
                rc["dsr_v2_n_vigente"] = VD.dsr(d[d.index >= d.ne(0).idxmax()], N_TOTAL)
                rc["dsr_v2_n_registry"] = VD.dsr(d[d.index >= d.ne(0).idxmax()], N_REGISTRY)
                rc["dsr_v2_n_rules"] = VD.dsr(d[d.index >= d.ne(0).idxmax()], len(RULES))
                rc["corr"] = {k: corr(d, o) for k, o in others.items()}
                bm = bull.reindex(d.index).fillna(False).astype(bool)
                tb = t[~bull.reindex(pd.to_datetime(t["t_in"]).dt.normalize()).fillna(False).astype(bool).to_numpy()]
                rc["bear"] = {"pnl_pct": round(float(d[~bm].sum() * 100), 2), "trades": int(len(tb)),
                              "ops_week": round(len(tb) / max(1e-9, (~bm).sum() / 7), 2),
                              "net_pct_trade": round(float(tb["net"].mean() * 100), 4) if len(tb) else None}
                rc["pnl_bull_pct"] = round(float(d[bm].sum() * 100), 2)
                oos = full[full["t_in"] >= L.OOS_START]
                do = daily(oos, start=L.OOS_START, end=end)
                rc["oos"] = {"trades": int(len(oos)), "pnl_pct": round(float(do.sum() * 100), 2),
                             "sharpe": round(L.sharpe(do), 3)}
                last = full[full["t_in"] >= end - pd.Timedelta("90D")]
                rc["ops_week_last90"] = round(len(last) / (90 / 7), 2)
                rob = {}
                for lab, kw in (("open-30", {"open_utc": "14:00"}), ("open+30", {"open_utc": "15:00"}),
                                ("close-30", {"close_utc": "21:30"}), ("close+30", {"close_utc": "22:30"})):
                    tr = l1(k15, fund, h, **kw)
                    tr = tr[tr["t_in"] < L.OOS_START]
                    dr = daily(tr)
                    rob[lab] = {"sharpe": round(L.sharpe(dr), 3), "net_pct_trade": round(float(tr["net"].mean() * 100), 4)}
                rc["robust"] = rob
                daily(full, end=end).to_csv(os.path.join(OUT, f"daily_9_{h}.csv"), header=["pnl"])
            r[ck] = rc
            print(h, ck, rc["is"], rc.get("wf"), flush=True)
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
        res["hyp"][h] = r
    json.dump(res, open(os.path.join(OUT, "results_9.json"), "w"), indent=1, default=str)
    print(json.dumps({h: [v["verdict"], v["checks"]] for h, v in res["hyp"].items()}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
        open(os.path.join(OUT, "DONE_9"), "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
    except Exception:  # noqa: BLE001
        open(os.path.join(OUT, "DONE_9"), "w").write("FAIL\n" + traceback.format_exc())
        raise
