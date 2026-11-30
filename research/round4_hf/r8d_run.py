"""Ronda 8D · CFTC TFF gestores de activos en CME BTC → BTC/ETH: C1 de PREREG_8D_cot.md (4 variantes). @quant.

    ~/.cache/opentrading_round4/venv/bin/python research/round4_hf/r8d_run.py

Elige variante por Sharpe IS (hasta 2026-05-31), escribe out/r8d_IS_frozen.json y recién entonces calcula el OOS.
Controles (no suman a N): placebo de tiempo (50), ±20 % de k y H, costos ×2, mitades, toro/oso, corr. con la 6.
"""
import json
import os
import traceback

import numpy as np
import pandas as pd

import hf_lib as L
import r5a_run as A
import run_round4b as R4B

OUT = A.OUT
N_TOTAL, N_ROUND = int(os.environ.get("N_TOTAL", 881 if os.environ.get("COT_GRP") != "Lev_Money" else 885)), 4
IS_END = A.IS_END
START = max(L.START, pd.Timestamp("2021-06-01"))
SEED = 20261130
SFX = os.environ.get("COT_SFX", "")


R7Q = os.path.expanduser("~/.cache/opentrading_round4/r7p")
COT = os.path.expanduser("~/.cache/opentrading_round4/r8d")
PAIRS_8D = ["BTCUSDT", "ETHUSDT"]


def load_cot(grp="Asset_Mgr"):
    import zipfile
    from pandas.tseries.holiday import USFederalHolidayCalendar
    fr = []
    for y in range(2020, 2027):
        with zipfile.ZipFile(os.path.join(COT, f"fin_{y}.zip")) as z:
            fr.append(pd.read_csv(z.open(z.namelist()[0]), low_memory=False))
    c = pd.concat(fr)
    c = c[c["CFTC_Contract_Market_Code"].astype(str).str.strip() == "133741"].copy()
    c["d"] = pd.to_datetime(c["Report_Date_as_YYYY-MM-DD"])
    c = c.drop_duplicates("d").sort_values("d").set_index("d")
    net = (c[f"{grp}_Positions_Long_All"] - c[f"{grp}_Positions_Short_All"]) / c["Open_Interest_All"]
    dl = net.diff()
    z = dl / dl.rolling(52, min_periods=26).std().shift(1)
    z = z[~((z.index >= "2025-09-30") & (z.index <= "2025-11-25"))]
    hol = set(USFederalHolidayCalendar().holidays("2019-01-01", "2027-12-31"))
    ts = []
    for d in z.index:
        wk = [d - pd.Timedelta(days=1) + pd.Timedelta(days=i) for i in range(5)]  # lun-vie de la semana del reporte (martes)
        fri = d + pd.Timedelta(days=3)
        t = fri + pd.Timedelta(hours=20)
        if any(x in hol for x in wk):
            t = fri + pd.Timedelta(days=3, hours=20)
        ts.append(t)
    return pd.Series(z.to_numpy(), index=pd.DatetimeIndex(ts)).dropna()


def load():
    raw = L.load()
    D = {"funding": raw["funding"], "h1": {}, "ok": PAIRS_8D}
    for s in PAIRS_8D:
        X = pd.read_parquet(os.path.join(R7Q, f"{s}_1h.parquet")).asfreq("1h").ffill()
        D["h1"][s] = X[["open", "high", "low", "close"]]
    zc = load_cot(os.environ.get("COT_GRP", "Asset_Mgr"))
    if os.environ.get("COT_GRP") == "Lev_Money":
        zc = -zc  # C2: corto que se achica (z>0) -> corto
    idx = D["h1"]["BTCUSDT"].index
    if idx.tz is not None:
        zc.index = zc.index.tz_localize(idx.tz)
    D["Z"] = zc.reindex(idx)  # NaN salvo en la barra de la señal
    return D


def pairs_for(h, D):
    return list(D["ok"])


def signal(D, s, h, p, sc=1.0):
    k, H = p
    H = max(1, int(round(H * sc)))
    k = k * sc
    Z = D["Z"]
    a = np.zeros(len(Z), dtype=int)
    zz = Z.to_numpy()
    ok = ~np.isnan(zz)
    a[ok & (zz >= k)] = 1
    a[ok & (zz <= -k) & (zz < 0)] = -1
    a[Z.index < START] = 0
    X = D["h1"][s]
    a = pd.Series(a, index=Z.index).reindex(X.index).fillna(0).astype(int).to_numpy()
    return a, H

def run(D, h, p, sc=1.0, roll=None):
    parts = []
    for s in pairs_for(h, D):
        X = D["h1"][s]
        sig, H = signal(D, s, h, p, sc)
        if roll is not None:
            m = X.index >= START
            sig = sig.copy()
            sig[m] = np.roll(sig[m], roll)
        t = L.trades_from_signals(X, sig, H, D["funding"][s])
        t["pair"] = s
        parts.append(t)
    return pd.concat(parts, ignore_index=True)


def stats(t, start, end):
    d = L.daily_series(t, n_pairs=2, start=start, end=end)
    weeks = (d.index[-1] - d.index[0]).days / 7
    return d, {"trades": int(len(t)), "ops_week": round(len(t) / weeks, 2),
               "gross_pct": round(float(t["gross"].mean() * 100), 4) if len(t) else None,
               "net_pct": round(float(t["net"].mean() * 100), 4) if len(t) else None,
               "win": round(float((t["net"] > 0).mean()), 3) if len(t) else None,
               "pnl_pct": round(float(d.sum() * 100), 2), "sharpe": round(L.sharpe(d), 3),
               "maxdd_pct": round(L.max_dd(d) * 100, 2)}


G = [(0.0, 72), (0.0, 120), (0.5, 72), (0.5, 120)]
HYP = {"C1": G} if os.environ.get("COT_GRP") != "Lev_Money" else {"C2": G}


def main():
    D = load()
    cov = {}
    e6 = pd.read_csv(R4B.E6, index_col=0, parse_dates=True).iloc[:, 0]
    btc_d = L.resample(L.load()["k15"]["BTCUSDT"], "1D")["close"]
    bull = (btc_d > btc_d.rolling(200).mean()).shift(1).fillna(False)
    end = D["h1"]["BTCUSDT"].index[-1].normalize() - pd.Timedelta("1D")
    res = {"n_total": N_TOTAL, "n_round": N_ROUND, "cost_rt": L.COST, "data_end": str(end.date()),
           "pairs": {h: pairs_for(h, D) for h in HYP}, "p_diag": cov, "hyp": {}}
    frozen, fulls = {}, {}
    rng = np.random.default_rng(SEED)
    for h, grid in HYP.items():
        rows = []
        for p in grid:
            full = run(D, h, p)
            rows.append({"params": list(p), "_full": full, "_t": full[full["t_in"] < L.OOS_START].reset_index(drop=True)})
        ds = [stats(r["_t"], START, IS_END) for r in rows]
        j = int(np.argmax([x[1]["sharpe"] for x in ds]))
        d, st = ds[j]
        bp = tuple(rows[j]["params"])
        r = {"best": list(bp), "grid": [{"params": rr["params"], **x[1]} for rr, x in zip(rows, ds)], "is": st}
        wt, segs = R4B.walk_forward(rows, IS_END + pd.Timedelta("1D"))
        wd = L.daily_series(wt, n_pairs=2, start=pd.Timestamp("2022-01-01"), end=IS_END)
        r["wf"] = {"sharpe": round(L.sharpe(wd), 3), "pnl_pct": round(float(wd.sum() * 100), 2),
                   "ops": int(len(wt)), "segs": [x["params"] for x in segs]}
        r["dsr_N%d" % N_TOTAL] = A.VD.dsr(d, N_TOTAL)
        r["dsr_Nround"] = A.VD.dsr(d, N_ROUND)
        o = e6.reindex(d.index).fillna(0)
        m = (d != 0) | (o != 0)
        r["corr_e6"] = round(float(d[m].corr(o[m])), 3) if m.sum() > 30 else None
        bm = bull.reindex(d.index).fillna(False).astype(bool)
        r["pnl_bull_pct"], r["pnl_bear_pct"] = round(float(d[bm].sum() * 100), 2), round(float(d[~bm].sum() * 100), 2)
        r["x2_pnl_pct"] = round(float(L.daily_series(rows[j]["_t"], n_pairs=2, start=START, end=IS_END, cost_mult=2).sum() * 100), 2)
        half = pd.Timestamp("2023-12-01")
        r["halves_pnl_pct"] = [round(float(d[d.index < half].sum() * 100), 2), round(float(d[d.index >= half].sum() * 100), 2)]
        rob = {}
        for sc in (0.8, 1.2):
            tt = run(D, h, bp, sc)
            rob[str(sc)] = stats(tt[tt["t_in"] < L.OOS_START], START, IS_END)[1]
        r["robust_pm20"] = rob
        ti = pd.to_datetime(rows[j]["_t"]["t_in"]).sort_values()
        r["episodes_is"] = int(1 + (ti.diff() > pd.Timedelta("48h")).sum()) if len(ti) else 0
        tt = rows[j]["_t"]
        r["by_side"] = {str(sd): {"trades": int((tt["side"] == sd).sum()), "net_pct": round(float(tt.loc[tt["side"] == sd, "net"].mean() * 100), 4) if (tt["side"] == sd).any() else None} for sd in (1, -1)}
        r["is_sin_top10_dias_pct"] = round(float(d.sort_values().iloc[:-10].sum() * 100), 2)
        ps = []
        for _ in range(50):
            sh = int(rng.integers(7 * 24, 180 * 24))  # barras de 1 h
            pt = run(D, h, bp, roll=sh)
            ps.append(stats(pt[pt["t_in"] < L.OOS_START], START, IS_END)[1]["sharpe"])
        r["placebo_time"] = {"n": 50, "mean_sharpe": round(float(np.mean(ps)), 3),
                             "p": round(float(np.mean(np.array(ps) >= st["sharpe"])), 3)}
        d.to_csv(os.path.join(OUT, f"daily_8D{os.environ.get('COT_SFX', '')}_{h}_IS.csv"), header=["pnl"])
        fulls[h], frozen[h], res["hyp"][h] = rows[j]["_full"], list(bp), r
        print(h, r["best"], st, "WF", r["wf"]["sharpe"], "placebo", r["placebo_time"], flush=True)
    json.dump({"frozen_at": pd.Timestamp.now("UTC").isoformat(), "variants": frozen},
              open(os.path.join(OUT, f"r8d{SFX}_IS_frozen.json"), "w"), indent=1)
    for h, full in fulls.items():  # OOS sellado hasta aquí
        oos = full[full["t_in"] >= L.OOS_START]
        res["hyp"][h]["oos"] = stats(oos, L.OOS_START, end)[1] if len(oos) else {"trades": 0}
    json.dump(res, open(os.path.join(OUT, f"results_8D{SFX}.json"), "w"), indent=1, default=str)


if __name__ == "__main__":
    try:
        main()
        open(os.path.join(OUT, f"DONE_8D{SFX}"), "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
    except Exception:  # noqa: BLE001
        open(os.path.join(OUT, f"DONE_8D{SFX}"), "w").write("FAIL\n" + traceback.format_exc())
        raise
