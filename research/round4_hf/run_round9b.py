"""Ronda 9 (T-35): L17 Bouri, Lau, Saeed, Wang y Zhao (2021) FPAR S=182, literal (PREREG_9.md §L17).

    ~/.cache/opentrading_round4/venv/bin/python research/round4_hf/run_round9b.py

Salida: out/results_9b.json, out/daily_9_L17.csv y out/DONE_9b (también si falla).
Una regla; S=146/218 solo como robustez.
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
N_TOTAL = 514          # N vigente: 510 + L1a-c + L17
N_RULES_REG = 4        # §2.2-bis: reglas corridas del registro (L1a, L1b, L1c, L17)
N_REG_ROWS = 18        # filas del registro (cota conservadora)
LB_CRIT = 3.841458820694124   # chi2(1) al 95 %


def _lb_reject(x):
    x = x - x.mean()
    n = len(x)
    den = (x * x).sum()
    if den <= 0:
        return False
    r1 = (x[1:] * x[:-1]).sum() / den
    return n * (n + 2) * r1 * r1 / (n - 1) > LB_CRIT


def _ar1_fc(x):
    a = np.vstack([np.ones(len(x) - 1), x[:-1]]).T
    c, phi = np.linalg.lstsq(a, x[1:], rcond=None)[0]
    return c + phi * x[-1]


def l17(k15, funding, S=182):
    o = k15["open"]
    days = pd.date_range(k15.index[0].normalize() + pd.Timedelta("1D"), k15.index[-1].normalize() - pd.Timedelta("1D"), freq="D")
    grid = pd.timedelta_range("0min", periods=97, freq="15min")
    P = np.vstack([o.reindex(d + grid).to_numpy() for d in days])
    ok = np.isfinite(P).all(1)
    Y = 100 * (np.log(P) - np.log(P[:, :1]))
    sig = pd.Series(0, index=k15.index)
    hold = pd.Series(0, index=k15.index)
    pos = {t: i for i, t in enumerate(k15.index)}
    nK = []
    for t in range(S - 1, len(days) - 1):
        w = np.arange(t - S + 1, t + 1)
        w = w[ok[w]]
        if len(w) < S * 0.9 or not ok[t + 1]:
            continue
        Yw = Y[w]
        mu = Yw.mean(0)
        Z = Yw - mu
        lam, vec = np.linalg.eigh(Z.T @ Z / len(w))
        lam, vec = lam[::-1], vec[:, ::-1]
        K = int(np.searchsorted(np.cumsum(lam) / lam.sum(), 0.90) + 1)
        nK.append(K)
        sc = Z @ vec[:, :K]
        th = np.array([_ar1_fc(sc[:, j]) if _lb_reject(sc[:, j]) else 0.0 for j in range(K)])
        yh = mu + vec[:, :K] @ th
        umin = int(np.argmin(yh))
        umax = umin + int(np.argmax(yh[umin:]))
        if umax <= umin:
            continue
        t_entry = days[t + 1] + grid[umin]
        e = pos.get(t_entry)
        if e is None or e == 0:
            continue
        sig.iloc[e - 1] = 1
        hold.iloc[e - 1] = umax - umin
    tr = L.trades_from_signals(k15, sig.to_numpy(), hold.to_numpy(), funding)
    tr["op"] = 1
    tr.attrs["K"] = (float(np.mean(nK)), int(min(nK)), int(max(nK))) if nK else None
    return tr


def main():
    raw = L.load()
    k15, fund = raw["k15"]["BTCUSDT"], raw["funding"]["BTCUSDT"]
    btc_d = L.resample(k15, "1D")["close"]
    bull = (btc_d > btc_d.rolling(200).mean()).shift(1).fillna(False)
    end = pd.Timestamp(k15.index[-1]).normalize() - pd.Timedelta("1D")
    others = {"e6": pd.read_csv(R4B.E6, index_col=0, parse_dates=True).iloc[:, 0],
              "X7": pd.read_csv(R9.X7, index_col=0, parse_dates=True)["pnl"],
              "R7c": pd.read_csv(R9.R7C, index_col=0, parse_dates=True)["pnl"],
              "F1": pd.read_csv(R9.F1, index_col=0, parse_dates=True)["pnl"]}
    res = {"n_vigente": N_TOTAL, "n_2_2_bis_rules": N_RULES_REG, "n_registry_rows": N_REG_ROWS,
           "data_end": str(end.date()), "hyp": {}}
    h = "L17"
    r = {}
    for ck, cost in (("c014", 0.0014), ("maker", 0.00075), ("x2", 0.0028)):
        L.COST = cost
        full = l17(k15, fund)
        t = full[full["t_in"] < L.OOS_START].reset_index(drop=True)
        d = R9.daily(t)
        rc = {"is": R9.stats(t, d), "K_mean_min_max": full.attrs.get("K"),
              "hold_bars_mean": round(float((pd.to_datetime(t["t_out"]) - pd.to_datetime(t["t_in"])).dt.total_seconds().mean() / 900), 1)}
        if ck == "c014":
            wd = d[d.index >= R5.WF_START]
            rc["wf"] = {"sharpe": round(L.sharpe(wd), 3), "pnl_pct": round(float(wd.sum() * 100), 2),
                        "note": "regla sin parámetros elegidos (ventana móvil del paper): WF 730/182 = misma regla 2022→IS_END"}
            dd = d[d.index >= d.ne(0).idxmax()]
            rc["dsr_v2_n_vigente"] = R9.VD.dsr(dd, N_TOTAL)
            rc["dsr_v2_n_2_2_bis"] = R9.VD.dsr(dd, N_RULES_REG)
            rc["dsr_v2_n_registry_rows"] = R9.VD.dsr(dd, N_REG_ROWS)
            rc["corr"] = {k: R9.corr(d, o) for k, o in others.items()}
            bm = bull.reindex(d.index).fillna(False).astype(bool)
            tb = t[~bull.reindex(pd.to_datetime(t["t_in"]).dt.normalize()).fillna(False).astype(bool).to_numpy()]
            rc["bear"] = {"pnl_pct": round(float(d[~bm].sum() * 100), 2), "trades": int(len(tb)),
                          "ops_week": round(len(tb) / max(1e-9, (~bm).sum() / 7), 2),
                          "net_pct_trade": round(float(tb["net"].mean() * 100), 4) if len(tb) else None}
            rc["pnl_bull_pct"] = round(float(d[bm].sum() * 100), 2)
            oos = full[full["t_in"] >= L.OOS_START]
            do = R9.daily(oos, start=L.OOS_START, end=end)
            rc["oos"] = {"trades": int(len(oos)), "pnl_pct": round(float(do.sum() * 100), 2), "sharpe": round(L.sharpe(do), 3)}
            last = full[full["t_in"] >= end - pd.Timedelta("90D")]
            rc["ops_week_last90"] = round(len(last) / (90 / 7), 2)
            rob = {}
            for S in (146, 218):
                tr = l17(k15, fund, S=S)
                tr = tr[tr["t_in"] < L.OOS_START]
                rob[f"S={S}"] = {"sharpe": round(L.sharpe(R9.daily(tr)), 3), "net_pct_trade": round(float(tr["net"].mean() * 100), 4)}
            rc["robust"] = rob
            R9.daily(full, end=end).to_csv(os.path.join(OUT, f"daily_9_{h}.csv"), header=["pnl"])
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
    r["pass_2_2_bis"] = all(v for k, v in ok.items() if k != "dsr_v2>=0.50") and m["dsr_v2_n_2_2_bis"]["dsr"] >= 0.50
    refuted = m["wf"]["sharpe"] <= 0 or x2["is"]["pnl_pct"] < 0
    r["verdict"] = "edge" if r["candidate_5_1"] else ("refutada" if refuted else "débil")
    res["hyp"][h] = r
    json.dump(res, open(os.path.join(OUT, "results_9b.json"), "w"), indent=1, default=str)
    print(json.dumps({h: [r["verdict"], r["checks"]]}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
        open(os.path.join(OUT, "DONE_9b"), "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
    except Exception:  # noqa: BLE001
        open(os.path.join(OUT, "DONE_9b"), "w").write("FAIL\n" + traceback.format_exc())
        raise
