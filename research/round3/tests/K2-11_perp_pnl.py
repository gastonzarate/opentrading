"""K2-11 cierre: P&L ejecutable en el perp y controles finales (criterios del TL, mensaje 3f6f9a36).

Definiciones fijadas ANTES de correr (iguales a K2-08, revisor ronda 3):
- Eventos: los de tests/K2-11.py (debut del perp USDT-M, anuncio 0-72 h antes, spot >= 14 d previo).
- Trade: short TOKENUSDT perp / long BTCUSDT perp, notional 1:1. Entrada en el cierre de t+1h, salida en t+121h (5 d).
- Retornos SIMPLES de cada pata (no log). Funding real de las dos patas en (t+1h, t+121h].
- Costos: 0.08 % RT por pata (0.16 % total) + slippage del token 50 bp por lado (sensibilidad 100 bp) + 5 bp por lado en BTC.
- Sharpe por tiempo (P&L diario repartido en los días del trade, sqrt(365)); t por mes; cola izquierda (peor, p5, maxDD acumulado 1x).
- Controles: OOS 60/40 por fecha de debut (bruto y neto); spot >= 30 d (contraste de T3); placebo emparejado por pump previo
  (review/K2-11_preaudit.matched_bins, >= 5000 réplicas).
- Variantes evaluadas en este script: 1 primaria (50 bp) + sensibilidad 100 bp + subuniverso spot>=30d. Total de la hipótesis
  con las 4 de K2-11.py: 6 variantes declaradas (Bonferroni x6 sobre la primaria).
Salida: results/extra/K2-11_perp_pnl.json (complementa results/K2-11.json; no reemplaza el veredicto por sí solo).
"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "review"))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import harness  # noqa: E402
from harness.data import binance  # noqa: E402
from harness.events import window_returns  # noqa: E402
from t5 import sources  # noqa: E402

S, E = pd.Timedelta("1h"), pd.Timedelta("121h")
FEES = 0.0016
BTC_SLIP_SIDE = 5 / 1e4
data_end = getattr(harness, "data_end", lambda: None)()

d = sources.binance_perp_debuts()
gap = (d["t"] - d["t_ann"]).dt.total_seconds() / 3600
ev = d[d["t"].notna() & d["spot_first"].notna() & (gap >= 0) & (gap <= 72) & (d["spot_first"] < d["t"] - pd.Timedelta("14D"))]
ev = ev.drop_duplicates("token").reset_index(drop=True)
if data_end is not None:
    ev = ev[ev["t"] + E <= data_end].reset_index(drop=True)
n_candidates = len(ev)

tasks = [(r.token + "USDT", "1h", "um", None, None) for r in ev.itertuples()] + [("BTCUSDT", "1h", "um", None, None)]
got, err = sources.prefetch_klines(tasks)
btc_p = got.pop(("BTCUSDT", "um"))
perp = {k[0][:-4]: v for k, v in got.items()}
excl = {"sin_klines_perp": [], "perp_no_opera_a_t+1h": [], "sin_funding": [], "ventana_incompleta": []}
fb = binance.funding_rate("BTCUSDT")
rows = []
for r in ev.itertuples():
    c = perp.get(r.token)
    if c is None:
        excl["sin_klines_perp"].append(r.token); continue
    if c.index[0] > r.t + S:
        excl["perp_no_opera_a_t+1h"].append(r.token); continue
    if c.index[-1] < r.t + E:
        excl["ventana_incompleta"].append(r.token); continue
    a = pd.DatetimeIndex([r.t])
    xt = float(np.exp(window_returns(c, a, S, E).iloc[0]) - 1)
    xb = float(np.exp(window_returns(btc_p, a, S, E).iloc[0]) - 1)
    try:
        ft = binance.funding_rate(r.token + "USDT")
    except Exception:  # noqa: BLE001
        excl["sin_funding"].append(r.token); continue
    w = lambda f: float(f[(f.index > r.t + S) & (f.index <= r.t + E)].sum())  # noqa: E731
    rows.append({"token": r.token, "t": r.t, "spot_first": r.spot_first, "tok_simple": xt, "btc_simple": xb,
                 "gross": -xt + xb, "funding": w(ft) - w(fb)})
P = pd.DataFrame(rows).sort_values("t").reset_index(drop=True)


def stats(df, slip_bp):
    net = df["gross"] + df["funding"] - (FEES + 2 * slip_bp / 1e4 + 2 * BTC_SLIP_SIDE)
    days = pd.date_range(df.t.min().floor("D"), (df.t.max() + E).ceil("D"), freq="D", tz="UTC")
    daily = pd.Series(0.0, index=days)
    for t, x in zip(df["t"], net):
        idx = daily.loc[(t + S).floor("D"):(t + E).floor("D")].index
        daily.loc[idx] += x / max(len(idx), 1)
    eq = net.cumsum()
    mon = net.groupby(df["t"].dt.strftime("%Y-%m")).mean()
    t_m = float(mon.mean() / (mon.std(ddof=1) / np.sqrt(len(mon)))) if len(mon) > 2 else None
    span_w = max((df.t.max() - df.t.min()).days / 7, 1)
    return {"slippage_bp_per_side_token": slip_bp, "n": int(len(df)), "mean_gross": float(df.gross.mean()),
            "mean_funding": float(df.funding.mean()), "funding_min": float(df.funding.min()),
            "mean_net": float(net.mean()), "median_net": float(net.median()), "win_rate": float((net > 0).mean()),
            "sum_net_1x": float(net.sum()), "worst_trade": float(net.min()), "worst_token": df.loc[net.idxmin(), "token"],
            "p5": float(net.quantile(0.05)), "max_dd_cumsum_1x": float((eq - eq.cummax()).min()),
            "sharpe_by_time_daily": float(daily.mean() / daily.std() * np.sqrt(365)) if daily.std() > 0 else None,
            "t_by_month": t_m, "n_months": int(len(mon)), "pct_months_positive": float((mon > 0).mean()),
            "trades_per_week": float(len(df) / span_w)}


out = {"definitions": __doc__, "data_end": str(data_end), "n_candidates": n_candidates, "n_trades": int(len(P)),
       "exclusions": {k: v for k, v in excl.items()}, "exclusion_counts": {k: len(v) for k, v in excl.items()},
       "download_errors": len(err)}
out["primary_50bp"] = stats(P, 50)
out["sens_100bp"] = stats(P, 100)
cut = P["t"].iloc[int(len(P) * 0.6)]
out["oos_60_40"] = {"split": str(cut), "is": stats(P[P.t < cut], 50), "oos": stats(P[P.t >= cut], 50)}
P30 = P[P["spot_first"] < P["t"] - pd.Timedelta("30D")]
out["spot_ge_30d_50bp"] = stats(P30, 50) if len(P30) > 10 else {"n": int(len(P30))}

# placebo emparejado por pump previo (código de R, sobre retornos log spot vs BTC como en la pre-auditoría)
try:
    import importlib.util
    spec = importlib.util.spec_from_file_location("k211pre", ROOT / "review" / "K2-11_preaudit.py")
    pre = importlib.util.module_from_spec(spec); spec.loader.exec_module(pre)
    btc = binance.klines("BTCUSDT", "1h", "spot")["close"]
    H = pd.Timedelta("1h"); recs, pan = [], []
    for r in ev.itertuples():
        try:
            c = binance.klines(r.spot_symbol, "1h", "spot", start=(r.t - pd.Timedelta("75D")).tz_convert(None),
                               end=min(r.t + pd.Timedelta("75D"), data_end or pd.Timestamp.now(tz="UTC")).tz_convert(None))["close"]
        except Exception:  # noqa: BLE001
            continue
        rel = (np.log(c) - np.log(btc.reindex(c.index))).dropna()
        if len(rel) < 24 * 60:
            continue
        at = lambda x: rel.reindex(rel.index.union(x)).ffill().reindex(x).to_numpy()  # noqa: E731
        t0 = pd.DatetimeIndex([r.t])
        rec = {"token": r.token, "t": r.t, "pre48": float(at(t0)[0] - at(t0 - 48 * H)[0]),
               "car_1_121": float(at(t0 + 121 * H)[0] - at(t0 + H)[0])}
        recs.append(rec)
        grid = rel.index[(rel.index >= rel.index[0] + 48 * H) & (rel.index <= rel.index[-1] - 121 * H)][::121]
        grid = grid[np.abs((grid - r.t).total_seconds()) > 10 * 86400]
        pre48, post = at(grid) - at(grid - 48 * H), at(grid + 121 * H) - at(grid + H)
        pan += [{"token": r.token, "pre48": p, "car": q, "debut": 0} for p, q in zip(pre48, post) if np.isfinite(p) and np.isfinite(q)]
    Ev, Pn = pd.DataFrame(recs), pd.DataFrame(pan)
    Eo = Ev.sort_values("t").reset_index(drop=True); c6 = Eo["t"].iloc[int(len(Eo) * 0.6)]
    out["pump_matched_placebo"] = {"all": pre.matched_bins(Ev, Pn, n_rep=5000),
                                   "is": pre.matched_bins(Eo[Eo.t < c6], Pn, n_rep=5000),
                                   "oos": pre.matched_bins(Eo[Eo.t >= c6], Pn, n_rep=5000), "split": str(c6)}
except Exception as ex:  # noqa: BLE001
    out["pump_matched_placebo"] = {"error": str(ex)[:300]}

dst = ROOT / "results" / "extra"; dst.mkdir(parents=True, exist_ok=True)
json.dump(out, open(dst / "K2-11_perp_pnl.json", "w"), indent=1, default=str)
P.to_csv(dst / "K2-11_perp_trades.csv", index=False)  # para Sharpe MTM diario
print(json.dumps({k: v for k, v in out.items() if k != "definitions"}, indent=1, default=str)[:6000])
