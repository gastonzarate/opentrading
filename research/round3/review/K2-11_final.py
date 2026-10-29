"""Re-corrida independiente de K2-11 (R) con los 5 criterios del TL y los contrastes extra.
Sin harness.battery/events ni t5.panel: solo loaders (binance.klines, binance.funding_rate, sources.binance_perp_debuts).
Reusa de K2-11_preaudit.py solo `matched_bins` (placebo por tramos finos de pump previo).

Criterios (TL):
 1. Bonferroni de la primaria (5 variantes de T5).
 2. Exceso sobre el placebo emparejado por pump con p<0.05 (5000 réplicas).
 3. OOS 60/40 por fecha de debut: mismo signo y orden en el CAR crudo y en el exceso.
 4. P&L neto >0 en el perp: retornos simples, funding real de las dos patas, 0.16 % RT, slippage 50/100 bp por lado en el
    token y 5 bp por lado en BTC; peor trade, p5, maxDD, t por mes, Sharpe por tiempo.
 5. Magnitud = exceso.
Extra: universo spot ≥14 d vs ≥30 d antes del perp; control por vol y retorno previos (regresión en el panel).
Corte: OT_DATA_END=2026-10-28T00:00Z (solo eventos con t+121h ≤ corte).
"""
import importlib.util
import os
import sys

import numpy as np
import pandas as pd
import statsmodels.api as sm

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, ".."))
from harness.data import binance  # noqa: E402
from t5 import sources  # noqa: E402

spec = importlib.util.spec_from_file_location("pre", os.path.join(HERE, "K2-11_preaudit.py"))
pre = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pre)

H = pd.Timedelta("1h")
CUT = pd.Timestamp("2026-10-28", tz="UTC")
CUT_N = CUT.tz_convert(None)


def build(min_spot_days):
    d = sources.binance_perp_debuts()
    gap = (d["t"] - d["t_ann"]).dt.total_seconds() / 3600
    why = {"anuncios parseados": len(d), "sin vela perp": int(d["t"].isna().sum()), "sin spot": int(d["spot_first"].isna().sum())}
    ok = d["t"].notna() & d["spot_first"].notna()
    why["debut fuera de 0-72 h del anuncio"] = int((ok & ~((gap >= 0) & (gap <= 72))).sum())
    ok &= (gap >= 0) & (gap <= 72)
    why[f"spot < {min_spot_days} d"] = int((ok & ~(d["spot_first"] < d["t"] - pd.Timedelta(f"{min_spot_days}D"))).sum())
    ok &= d["spot_first"] < d["t"] - pd.Timedelta(f"{min_spot_days}D")
    why["posterior al corte"] = int((ok & ~(d["t"] + 121 * H <= CUT)).sum())
    ok &= d["t"] + 121 * H <= CUT
    ev = d[ok].drop_duplicates("token").reset_index(drop=True)
    btc = binance.klines("BTCUSDT", "1h", "spot", end=CUT_N)["close"]
    rows, pan = [], []
    for r in ev.itertuples():
        try:
            c = binance.klines(r.spot_symbol, "1h", "spot", start=(r.t - pd.Timedelta("75D")).tz_convert(None),
                               end=min(r.t + pd.Timedelta("75D"), CUT).tz_convert(None))["close"]
        except Exception:  # noqa: BLE001
            continue
        rel = (np.log(c) - np.log(btc.reindex(c.index))).dropna()
        if len(rel) < 24 * 60:
            continue
        def at(x):
            return rel.reindex(rel.index.union(x)).ffill().reindex(x).to_numpy()
        dr = rel.diff()
        def pvol(x):
            return np.array([dr.loc[t - 120 * H:t].std() * np.sqrt(24) for t in x])
        t0 = pd.DatetimeIndex([r.t])
        rows.append({"token": r.token, "t": r.t, "pre48": float(at(t0)[0] - at(t0 - 48 * H)[0]), "prevol": float(pvol(t0)[0]),
                     "car_1_121": float(at(t0 + 121 * H)[0] - at(t0 + H)[0])})
        grid = rel.index[(rel.index >= rel.index[0] + 120 * H) & (rel.index <= rel.index[-1] - 121 * H)][::121]
        grid = grid[np.abs((grid - r.t).total_seconds()) > 10 * 86400]
        for g_, p_, q_, v_ in zip(grid, at(grid) - at(grid - 48 * H), at(grid + 121 * H) - at(grid + H), pvol(grid)):
            if np.isfinite(p_) and np.isfinite(q_) and np.isfinite(v_):
                pan.append({"token": r.token, "pre48": p_, "car": q_, "prevol": v_, "debut": 0})
        pan.append({"token": r.token, "pre48": rows[-1]["pre48"], "car": rows[-1]["car_1_121"], "prevol": rows[-1]["prevol"], "debut": 1})
    return pd.DataFrame(rows), pd.DataFrame(pan).dropna(), why


def perp_pnl(E):
    btc_p = binance.klines("BTCUSDT", "1h", "um", end=CUT_N)["close"]
    fb = binance.funding_rate("BTCUSDT", "um", start=(E.t.min() - 24 * H).tz_convert(None), end=CUT_N)
    tr, paths = [], {}
    for r in E.itertuples():
        try:
            kp = binance.klines(r.token + "USDT", "1h", "um", start=(r.t - 2 * H).tz_convert(None), end=(r.t + 130 * H).tz_convert(None))["close"]
            fr = binance.funding_rate(r.token + "USDT", "um", start=(r.t - 2 * H).tz_convert(None), end=(r.t + 130 * H).tz_convert(None))
        except Exception:  # noqa: BLE001
            continue
        e, x = r.t + H, r.t + 121 * H
        if e not in kp.index or x not in kp.index or e not in btc_p.index or x not in btc_p.index:
            continue
        fz = fr[(fr.index > e) & (fr.index <= x)]
        fbz = fb[(fb.index > e) & (fb.index <= x)]
        tr.append({"t": r.t, "token": r.token, "gross": -(kp[x] / kp[e] - 1) + (btc_p[x] / btc_p[e] - 1), "funding": fz.sum() - fbz.sum(),
                   "simple_ar": (kp[x] / kp[e] - 1) - (btc_p[x] / btc_p[e] - 1)})
        seg = (-(kp.loc[e:x].pct_change()) + btc_p.loc[e:x].pct_change()).iloc[1:]
        paths[f"{r.token}"] = seg + fz.reindex(seg.index).fillna(0) - fbz.reindex(seg.index).fillna(0)
    P = pd.DataFrame(tr)
    out = {"n": len(P), "AR simple medio %": round(P.simple_ar.mean() * 100, 2), "bruto short %": round(P.gross.mean() * 100, 2),
           "funding medio %": round(P.funding.mean() * 100, 3), "funding min %": round(P.funding.min() * 100, 2)}
    hp = pd.concat(paths, axis=1)
    res = {}
    for slip in (0.005, 0.01):
        cst = 0.0016 + 2 * slip + 2 * 0.0005
        net = P.gross + P.funding - cst
        bm = net.groupby(P.t.dt.strftime("%Y-%m")).mean()
        cost = pd.DataFrame(0.0, index=hp.index, columns=hp.columns)
        for c in hp.columns:
            s = hp[c].dropna()
            cost.at[s.index[0], c] -= cst / 2
            cost.at[s.index[-1], c] -= cst / 2
        port = (hp + cost).mean(axis=1, skipna=True)
        full = pd.Series(0.0, index=pd.date_range(port.index.min(), port.index.max(), freq="1h"))
        full.loc[port.index] = port.fillna(0)
        dd = (1 + full).resample("1D").prod() - 1
        eq = (1 + dd).cumprod()
        res[f"slip {int(slip * 1e4)} bp"] = {"neto medio %": round(net.mean() * 100, 2), "mediana %": round(net.median() * 100, 2),
                                             ">0": round((net > 0).mean(), 2), "peor %": round(net.min() * 100, 1), "p5 %": round(net.quantile(0.05) * 100, 1),
                                             "maxDD cartera %": round((eq / eq.cummax() - 1).min() * 100, 1),
                                             "t por mes": round(bm.mean() / bm.std(ddof=1) * np.sqrt(len(bm)), 2), "meses": len(bm),
                                             "Sharpe tiempo": round(dd.mean() / dd.std() * np.sqrt(365), 2)}
    out["escenarios"] = res
    return out


if __name__ == "__main__":
    for msd in (14, 30):
        E, P, why = build(msd)
        cl = E.groupby("t")["car_1_121"].mean()
        print(f"\n===== universo spot ≥{msd} d =====")
        print("exclusiones:", why)
        print(f"eventos {len(E)}, clusters {E.t.nunique()}: CAR log crudo {cl.mean() * 100:+.2f} %, t={cl.mean() / cl.std(ddof=1) * np.sqrt(len(cl)):+.2f}, pre48 {E.pre48.mean() * 100:+.1f} %")
        mb = pre.matched_bins(E, P, n_rep=5000)
        print("[2] exceso vs placebo emparejado por pump (pre48 ≥10 %):", mb, "| exceso =", round(mb["obs_%"] - mb["placebo_%"], 2), "pp")
        Eo = E.sort_values("t").reset_index(drop=True)
        cut = Eo.t.iloc[int(len(Eo) * 0.6)]
        for lab, part in (("IS", Eo[Eo.t < cut]), ("OOS", Eo[Eo.t >= cut])):
            m = part.groupby("t")["car_1_121"].mean()
            b = pre.matched_bins(part, P, n_rep=5000)
            print(f"[3] {lab} (desde {str(part.t.iloc[0])[:10]}): crudo {m.mean() * 100:+.2f} % (n={len(part)}) | exceso {b['obs_%'] - b['placebo_%']:+.2f} pp, p={b['p_bilateral']} (n={b['n_eventos']})")
        X = sm.add_constant(P[["debut", "pre48", "prevol"]])
        f = sm.OLS(P.car, X).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(P.token)[0]})
        print("[extra] CAR ~ debut + pre48 + prevol(5d), errores por token:", {k: (round(f.params[k], 4), round(f.pvalues[k], 4)) for k in f.params.index}, "n=", len(P))
        print(f"        prevol medio: debut {E.prevol.mean():.3f} vs panel sin debut {P[P.debut == 0].prevol.mean():.3f}")
        if msd == 14:
            print("[4] P&L en el perp:", perp_pnl(E))
