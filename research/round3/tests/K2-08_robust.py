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

# ---------------------------------------------------------------- v2: retornos SIMPLES, definicion de WL de R, cola, Sharpe por tiempo, t por mes, OOS del exceso, perp previo
def simple_excess(prices_, bench, ev):
    rows = []
    for _, r in ev.iterrows():
        c = prices_.get(r["token"])
        if c is None: continue
        a = pd.DatetimeIndex([r["t"]])
        xt = float(np.exp(window_returns(c, a, S, E).iloc[0]) - 1); xb = float(np.exp(window_returns(bench, a, S, E).iloc[0]) - 1)
        rows.append({"token": r["token"], "t": r["t"], "tok_simple": xt, "btc_simple": xb, "excess_simple": xt - xb})
    return pd.DataFrame(rows).dropna()
T2 = simple_excess(prices, btc, E_tge); T2["tge"] = 1
first_tge = T2["t"].min()
# definicion de WL (conciliada con R): 'Binance Will List' desde el primer TGE, excluyendo simbolos que son TGE, solo meses con ambos grupos
E_wl2 = E_wl[(E_wl["t"] >= first_tge) & ~E_wl["token"].isin(set(E_tge["token"]))]
W2 = simple_excess(prices, btc, E_wl2); W2["tge"] = 0
D2 = pd.concat([T2, W2], ignore_index=True); D2["month"] = D2["t"].dt.strftime("%Y-%m")
m2 = [m for m, g in D2.groupby("month") if g.tge.nunique() == 2]; Dm2 = D2[D2.month.isin(m2)].reset_index(drop=True)
def perm_month(df, col, n=10000, seed=0):
    rg = np.random.default_rng(seed); lab = df.tge.to_numpy(); val = df[col].to_numpy()
    grp = [np.where(df.month.to_numpy() == m)[0] for m in df.month.unique()]
    obs = val[lab == 1].mean() - val[lab == 0].mean(); null = np.empty(n)
    for i in range(n):
        l2 = lab.copy()
        for g in grp: l2[g] = rg.permutation(lab[g])
        null[i] = val[l2 == 1].mean() - val[l2 == 0].mean()
    return {"diff": float(obs), "p_two_sided": float((np.sum(np.abs(null) >= abs(obs)) + 1) / (n + 1)), "tge_mean": float(val[lab == 1].mean()), "wl_mean": float(val[lab == 0].mean()),
            "n_tge": int((lab == 1).sum()), "n_wl": int((lab == 0).sum()), "months": len(grp)}
out["v2_simple_returns"] = {"tge_all": {"n": len(T2), "mean_excess_simple": float(T2.excess_simple.mean()), "median": float(T2.excess_simple.median()), "mean_token_simple": float(T2.tok_simple.mean()),
                                         "hit_rate_excess_neg": float((T2.excess_simple < 0).mean())},
                            "wl_definition": f"'Binance Will List' con t >= primer TGE ({first_tge:%Y-%m-%d}), excluyendo simbolos TGE; mismo filtro de klines spot USDT y anuncio previo a la apertura (y anuncio no posterior a la apertura)",
                            "perm_month_simple": perm_month(Dm2, "excess_simple")}
Dm2s = Dm2.sort_values("t").reset_index(drop=True); cut = int(len(T2) * 0.6); split = T2.sort_values("t")["t"].iloc[cut]
def exc(df):
    a, b = df[df.tge == 1].excess_simple, df[df.tge == 0].excess_simple
    return {"n_tge": int(len(a)), "n_wl": int(len(b)), "excess_pp": float(a.mean() - b.mean()) if len(a) and len(b) else None}
out["v2_simple_returns"]["oos_excess"] = {"split": str(split), "is": exc(Dm2s[Dm2s.t < split]), "oos": exc(Dm2s[Dm2s.t >= split])}
# P&L perp: cola, Sharpe por tiempo y t por mes
P["net50"] = P["gross"] + P["funding"] - (0.0016 + 2 * 50 / 1e4 + 2 * 5 / 1e4)
P = P.sort_values("t").reset_index(drop=True)
eq = P["net50"].cumsum(); dd = float((eq - eq.cummax()).min())
days = pd.date_range(P.t.min().floor("D"), (P.t.max() + E).ceil("D"), freq="D", tz="UTC"); daily = pd.Series(0.0, index=days)
for _, r in P.iterrows():
    a, b = (r["t"] + S).floor("D"), (r["t"] + E).floor("D"); rng_d = daily.loc[a:b].index; daily.loc[rng_d] += r["net50"] / max(len(rng_d), 1)
sharpe_time = float(daily.mean() / daily.std() * np.sqrt(365)) if daily.std() > 0 else None
mon = P.groupby(P.t.dt.strftime("%Y-%m"))["net50"].mean(); t_month = float(mon.mean() / (mon.std(ddof=1) / np.sqrt(len(mon)))) if len(mon) > 2 else None
out["v2_pnl_perp_50bp"] = {"n": int(len(P)), "mean_net": float(P.net50.mean()), "median_net": float(P.net50.median()), "worst_trade": float(P.net50.min()), "worst_token": P.loc[P.net50.idxmin(), "token"],
                           "p5": float(P.net50.quantile(0.05)), "max_dd_cumsum": dd, "sharpe_by_time_daily": sharpe_time, "t_by_month": t_month, "n_months": int(len(mon)),
                           "funding_mean": float(P.funding.mean()), "funding_min": float(P.funding.min())}
# lista de TGE con perp previo (>=7 dias antes del spot) y su AR
pre = []
for r in E_p.itertuples():
    pf = prices_p[r.token].index[0] - pd.Timedelta("1h")
    if pf < r.t - pd.Timedelta("7D"):
        pre.append({"token": r.token, "t_spot": str(r.t), "perp_first": str(pf), "lead_days": float((r.t - pf) / pd.Timedelta("1D"))})
pre = pd.DataFrame(pre).merge(T2[["token", "excess_simple"]], on="token", how="left")
nopre = T2[~T2.token.isin(pre.token)]
out["v2_prior_perp"] = {"n_prior_perp_ge7d": int(len(pre)), "tokens": pre.to_dict("records"), "mean_excess_simple_prior_perp": float(pre.excess_simple.mean()) if len(pre) else None,
                        "mean_excess_simple_no_prior": float(nopre.excess_simple.mean()), "n_no_prior": int(len(nopre)),
                        "note": "Informativo, no cambia la primaria; el filtro 'sin historia previa' va como hipotesis nueva en la proxima ronda"}
json.dump(out, open(pathlib.Path(__file__).resolve().parents[1] / "results" / "extra" / "K2-08_robustness.json", "w"), indent=1, default=str)
print(json.dumps(out, indent=1, default=str)[:4500])
