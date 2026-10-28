"""K2-08: pruebas de robustez pedidas por el TL (tl-k2-08-candidate).
1) Exceso TGE vs 'Will List' 2024+ emparejado por mes (permutacion de etiquetas dentro de mes).
2) Regresion AR ~ dummy_TGE + rango de la primera hora (+ vol BTC 24h).
3) P&L neto en perps: funding real, 0.16% RT, slippage explicito.
4) Solapamiento con K2-11 (T5).
Salida: results/K2-08_robustness.json (no es un veredicto; complementa results/K2-08.json)."""
import sys, pathlib, json; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
import statsmodels.api as sm
src = open(pathlib.Path(__file__).with_name("K2-08.py")).read().split("kw = dict")[0]
exec(src)                                   # reutiliza eventos, precios spot/perp (E_tge, E_wl, prices, btc, prices_p, btc_p)
from harness.events import window_returns
from t5 import sources as t5src

S, E = pd.Timedelta("1h"), pd.Timedelta("73h")
def ar(prices_, bench, ev):
    rows = []
    for _, r in ev.iterrows():
        c = prices_.get(r["token"])
        if c is None: continue
        a = pd.DatetimeIndex([r["t"]])
        x = float(window_returns(c, a, S, E).iloc[0]); b = float(window_returns(bench, a, S, E).iloc[0])
        first = c.iloc[0:1]
        # rango primera hora: vela que abre en t (cierre = t+1h): high/low se toman de klines 1h
        rows.append({"token": r["token"], "t": r["t"], "ar": x - b, "r": x})
    return pd.DataFrame(rows).dropna()

# rango de la primera hora (high-low)/open de la primera vela spot
rng = {}
for tok in set(E_tge["token"]) | set(E_wl["token"]):
    try:
        k = binance.klines(tok + "USDT", "1h", "spot")
        rng[tok] = float((k["high"].iloc[0] - k["low"].iloc[0]) / k["open"].iloc[0])
    except Exception:
        pass
A = ar(prices, btc, E_tge); A["tge"] = 1
B = ar(prices, btc, E_wl); B["tge"] = 0
D = pd.concat([A, B], ignore_index=True)
D = D[D["t"] >= "2024-04-01"].copy()                         # misma epoca (HODLer/Megadrop empiezan 2024-04)
D["month"] = D["t"].dt.strftime("%Y-%m"); D["range_h1"] = D["token"].map(rng)
btc_d = btc.resample("1D").last()
btc_vol24 = np.log(btc).diff().rolling(24).std()
D["btc_vol24"] = [float(btc_vol24.asof(t)) for t in D["t"]]
out = {"n_tge": int(D["tge"].sum()), "n_willlist_2024+": int((1 - D["tge"]).sum())}
out["mean_ar_tge"], out["mean_ar_willlist"] = float(D[D.tge == 1].ar.mean()), float(D[D.tge == 0].ar.mean())
# 1) permutacion dentro de mes
months = [m for m, g in D.groupby("month") if g.tge.nunique() == 2]
Dm = D[D.month.isin(months)]
def stat(df, labels):
    return df.loc[labels == 1, "ar"].mean() - df.loc[labels == 0, "ar"].mean()
obs = stat(Dm, Dm.tge.to_numpy())
rg = np.random.default_rng(0); null = []
groups = [g.index.to_numpy() for _, g in Dm.groupby("month")]
lab = Dm.tge.to_numpy().copy(); idx_pos = {i: p for p, i in enumerate(Dm.index)}
for _ in range(10000):
    l2 = lab.copy()
    for g in groups:
        pos = [idx_pos[i] for i in g]; l2[pos] = rg.permutation(lab[pos])
    null.append(stat(Dm, l2))
null = np.array(null)
out["perm_month_matched"] = {"months": len(months), "n": int(len(Dm)), "diff_obs": float(obs), "p_two_sided": float((np.sum(np.abs(null) >= abs(obs)) + 1) / (len(null) + 1)),
                             "p_one_sided_tge_lower": float((np.sum(null <= obs) + 1) / (len(null) + 1))}
# 2) regresion
R = D.dropna(subset=["range_h1"])
X = sm.add_constant(R[["tge", "range_h1", "btc_vol24"]]); fit = sm.OLS(R["ar"], X).fit(cov_type="HC3")
out["regression"] = {"n": int(len(R)), **{k: {"coef": float(fit.params[k]), "t": float(fit.tvalues[k]), "p": float(fit.pvalues[k])} for k in fit.params.index}, "r2": float(fit.rsquared)}
# 3) P&L perp (short token perp / long BTC perp), funding real, costos
P = []
for _, r in E_p.iterrows():
    tok = r["token"]; c = prices_p[tok]
    a = pd.DatetimeIndex([r["t"]])
    xt = float(window_returns(c, a, S, E).iloc[0]); xb = float(window_returns(btc_p, a, S, E).iloc[0])
    try:
        ft = binance.funding_rate(tok + "USDT"); fb = binance.funding_rate("BTCUSDT")
        w = lambda f: float(f[(f.index > r["t"] + S) & (f.index <= r["t"] + E)].sum())
        fnd = w(ft) - w(fb)                                    # short token recibe f_token, long BTC paga f_btc
    except Exception:
        fnd = np.nan
    P.append({"token": tok, "t": r["t"], "gross": -(np.exp(xt) - 1) + (np.exp(xb) - 1), "funding": fnd})
P = pd.DataFrame(P).dropna(); span = max((P.t.max() - P.t.min()).days / 365.25, 0.25)
def pnl(slip_bp_side):
    cost = 0.0016 + 2 * slip_bp_side / 1e4 + 2 * 5 / 1e4        # fees 2 patas + slippage token (por lado) + 5bp por lado en BTC
    net = P["gross"] + P["funding"] - cost
    return {"slippage_bp_per_side_token": slip_bp_side, "cost_rt_total": float(cost), "mean_net": float(net.mean()), "median_net": float(net.median()),
            "win_rate": float((net > 0).mean()), "sharpe": float(net.mean() / net.std() * np.sqrt(len(P) / span)) if net.std() > 0 else None}
out["pnl_perp"] = {"n": int(len(P)), "mean_gross": float(P.gross.mean()), "mean_funding": float(P.funding.mean()), "median_gross": float(P.gross.median()),
                   "scenarios": [pnl(s) for s in (0, 25, 50, 100, 200)]}
# 4) solapamiento con K2-11
try:
    d11 = t5src.binance_perp_debuts()
    gap = (d11["t"] - d11["t_ann"]).dt.total_seconds() / 3600
    ev11 = d11[d11["t"].notna() & d11["spot_first"].notna() & (gap >= 0) & (gap <= 72) & (d11["spot_first"] < d11["t"] - pd.Timedelta("14D"))].drop_duplicates("token")
    both = sorted(set(ev11["token"]) & set(E_tge["token"]))
    inwin = []
    for tok in both:
        t0 = E_tge.loc[E_tge.token == tok, "t"].iloc[0]; t11 = ev11.loc[ev11.token == tok, "t"].iloc[0]
        inwin.append(bool(t0 + S <= t11 <= t0 + E))
    out["overlap_k2_11"] = {"k2_11_events": int(len(ev11)), "tge_events": int(len(E_tge)), "same_token": both, "n_same_token": len(both), "k2_11_debut_inside_tge_window": int(sum(inwin)),
                            "note": "K2-11 exige spot >=14 dias antes del perp; los TGE de HODLer/Megadrop debutan en spot casi a la par del perp, por eso casi no hay solapamiento por construccion"}
except Exception as ex:
    out["overlap_k2_11"] = {"error": str(ex)[:200]}
perp_before = int(sum((prices_p[r.token].index[0] - pd.Timedelta("1h")) < r.t - pd.Timedelta("1h") for r in E_p.itertuples()))
out["perp_listed_before_spot"] = perp_before
json.dump(out, open(pathlib.Path(__file__).resolve().parents[1] / "results" / "extra" / "K2-08_robustness.json", "w"), indent=1, default=str)
print(json.dumps(out, indent=1, default=str)[:4500])
