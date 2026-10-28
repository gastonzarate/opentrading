"""Pre-auditoría de K2-08 (T1) por R. Cálculo propio, sin harness.battery/events ni t5.panel.
Solo se reutilizan loaders de datos (binance_cms.articles, binance.klines, binance.funding_rate, sources.binance_perp_debuts).

1. Reproducción: AR = r_token - r_BTC (simple) en [t+1h, t+73h], t = apertura de la primera vela SYMUSDT spot,
   con el anuncio publicado antes de t+1h (entrada).
2. Control relevante (TL, punto 2): TGE vs listados ordinarios 'Binance Will List' de la misma época (>= primer TGE),
   sin tokens TGE en el grupo de control. Permutación de etiquetas DENTRO de cada mes calendario.
3. Covariables (punto 3): regresión AR ~ dummy_TGE + rango de la primera hora + vol realizada de BTC 24h previa.
4. P&L neto en perps (punto 5): short perp del token, long perp BTC, entrada en el cierre de t+1h y salida t+73h,
   funding real de las dos patas, 0.16 % RT y slippage explícito en la pata del token (50 y 100 bp por lado).
   Sharpe por base de tiempo: cartera equiponderada de los trades activos (horaria), días sin trade = 0,
   recortada al período entre el primer y el último trade.
5. OOS: mitad temporal. 6. Solapamiento con K2-11 (debuts de perp de T5).
"""
import os
import sys

import numpy as np
import pandas as pd
import statsmodels.api as sm

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from harness.data import binance, binance_cms  # noqa: E402  (datos)
from t5 import sources  # noqa: E402  (datos)

H = pd.Timedelta("1h")
END = pd.Timestamp("2026-10-28", tz="UTC")
END_N = END.tz_convert(None)   # los loaders esperan naive (UTC)
rng = np.random.default_rng(20261028)

a = binance_cms.articles(48)
sym_of = a.title.str.extract(r"\(([A-Z0-9]{2,12})\)")[0]
a = a.assign(sym=sym_of).dropna(subset=["sym"])
is_tge = a.title.str.contains(r"Introducing .* on Binance (?:HODLer Airdrops|Megadrop)", case=False, regex=True)
tge = a[is_tge].sort_values("release").drop_duplicates("sym")
wl = a[a.title.str.match(r"^Binance Will List ") & ~a["sym"].isin(set(tge["sym"]))].sort_values("release").drop_duplicates("sym")


def spot(s):
    try:
        k = binance.klines(s + "USDT", "1h", "spot", end=END_N)
        return k if len(k) >= 100 else None
    except Exception:
        return None


btc = binance.klines("BTCUSDT", "1h", "spot", end=END_N)
rows = []
for grp, df in (("TGE", tge), ("WL", wl)):
    for _, r in df.iterrows():
        k = spot(r["sym"])
        if k is None:
            continue
        t0 = k.index[0] - H
        if r["release"] > t0 + H:          # el anuncio debe ser conocido al entrar (cierre de la primera vela)
            continue
        e, x = t0 + H, t0 + 73 * H
        if x not in k.index or e not in btc.index or x not in btc.index:
            continue
        rt = k.at[x, "close"] / k.at[e, "close"] - 1
        rb = btc.at[x, "close"] / btc.at[e, "close"] - 1
        h1 = k.iloc[0]
        b24 = np.log(btc["close"].loc[t0 - 24 * H:t0]).diff().std() * np.sqrt(24)
        rows.append({"grp": grp, "sym": r["sym"], "t": t0, "ar": rt - rb, "lar": np.log1p(rt) - np.log1p(rb), "range_h1": h1["high"] / h1["low"] - 1, "btc_vol24": b24})
E = pd.DataFrame(rows).sort_values("t").reset_index(drop=True)
T, W = E[E.grp == "TGE"], E[E.grp == "WL"]
print(f"TGE n={len(T)} {T.t.min():%Y-%m-%d}..{T.t.max():%Y-%m-%d}  AR media {T.ar.mean():+.2%} mediana {T.ar.median():+.2%} hit(short) {(T.ar < 0).mean():.0%}")
print(f"TGE AR log(token/BTC) media {T.lar.mean():+.2%} (métrica de panel_event)")
print(f"WL total n={len(W)}  AR media {W.ar.mean():+.2%}")

# 2. Control de época: Will List desde el primer TGE, permutación de etiquetas dentro del mes
C = E[E.t >= T.t.min()].assign(m=lambda d: d.t.dt.strftime("%Y-%m"))
C = C[C.groupby("m")["grp"].transform(lambda g: g.nunique() == 2)]       # solo meses con ambos grupos
obs = C[C.grp == "TGE"].ar.mean() - C[C.grp == "WL"].ar.mean()
lab = C["grp"].to_numpy()
idx = [np.where(C.m.to_numpy() == m)[0] for m in C.m.unique()]
reps = []
for _ in range(20000):
    l2 = lab.copy()
    for ix in idx:
        l2[ix] = rng.permutation(l2[ix])
    reps.append(C.ar.to_numpy()[l2 == "TGE"].mean() - C.ar.to_numpy()[l2 == "WL"].mean())
reps = np.array(reps)
p_perm = (1 + (np.abs(reps) >= abs(obs)).sum()) / (len(reps) + 1)
print(f"\n[2] Misma época, meses con ambos grupos: TGE n={(C.grp == 'TGE').sum()} AR {C[C.grp == 'TGE'].ar.mean():+.2%} | "
      f"WL n={(C.grp == 'WL').sum()} AR {C[C.grp == 'WL'].ar.mean():+.2%} | dif {obs:+.2%}, p perm (intra-mes, bilateral) {p_perm:.4f}")
Cw = E[E.t >= T.t.min()]
print(f"    Sin exigir meses con ambos: TGE {Cw[Cw.grp == 'TGE'].ar.mean():+.2%} (n={(Cw.grp == 'TGE').sum()}) vs WL {Cw[Cw.grp == 'WL'].ar.mean():+.2%} (n={(Cw.grp == 'WL').sum()})")

# 3. Regresión con covariables (época >= primer TGE), errores HC1 y winsor 1 %
R = Cw.copy()
R["ar_w"] = R.ar.clip(R.ar.quantile(0.01), R.ar.quantile(0.99))
X = sm.add_constant(pd.DataFrame({"tge": (R.grp == "TGE").astype(float), "range_h1": R.range_h1, "btc_vol24": R.btc_vol24}))
f = sm.OLS(R.ar_w, X).fit(cov_type="HC1")
print("\n[3] AR ~ TGE + rango_h1 + vol BTC 24h:", {k: (round(f.params[k], 4), round(f.pvalues[k], 4)) for k in f.params.index}, f"n={len(R)}")

# 3b. Regresión en la definición oficial (universo de T1, retorno simple, HC3, sin winsor)
a_wl = a[a.title.str.match(r"^Binance Will List ")].sort_values("release").drop_duplicates("sym")
extra = []
for _, r in a_wl[a_wl.sym.isin(set(tge.sym))].iterrows():
    k = spot(r.sym)
    if k is None:
        continue
    t0 = k.index[0] - H
    e, x = t0 + H, t0 + 73 * H
    if r.release <= t0 + H and x in k.index and x in btc.index and not ((E.grp == "TGE") & (E.sym == r.sym) & (E.t == t0)).any():
        h1 = k.iloc[0]
        extra.append({"grp": "WL", "sym": r.sym, "t": t0, "ar": k.at[x, "close"] / k.at[e, "close"] - btc.at[x, "close"] / btc.at[e, "close"],
                      "range_h1": h1["high"] / h1["low"] - 1, "btc_vol24": np.log(btc["close"].loc[t0 - 24 * H:t0]).diff().std() * np.sqrt(24)})
R2 = pd.concat([E, pd.DataFrame(extra)], ignore_index=True)
R2 = R2[R2.t >= pd.Timestamp("2024-04-01", tz="UTC")]
X2 = sm.add_constant(pd.DataFrame({"tge": (R2.grp == "TGE").astype(float), "range_h1": R2.range_h1, "btc_vol24": R2.btc_vol24}))
f2 = sm.OLS(R2.ar, X2).fit(cov_type="HC3")
print("[3b] oficial (simple, universo T1, HC3):", {k: (round(f2.params[k], 4), round(f2.pvalues[k], 4)) for k in f2.params.index}, f"n={len(R2)}")

# 5. OOS por mitad temporal (TGE)
half = T.t.iloc[len(T) // 2]
print(f"\n[5] TGE IS (< {half:%Y-%m-%d}) {T[T.t < half].ar.mean():+.2%} n={(T.t < half).sum()} | OOS {T[T.t >= half].ar.mean():+.2%} n={(T.t >= half).sum()}")
for g, d in ((
        "IS", C[C.t < half]), ("OOS", C[C.t >= half])):
    print(f"    {g} exceso TGE-WL (misma época): {d[d.grp == 'TGE'].ar.mean() - d[d.grp == 'WL'].ar.mean():+.2%}")

# 4. P&L neto en perps con funding y slippage
btc_p = binance.klines("BTCUSDT", "1h", "um", end=END_N)["close"]
fb = binance.funding_rate("BTCUSDT", "um", start=(T.t.min() - 24 * H).tz_convert(None), end=END_N)
trades, paths = [], {}
for _, r in T.iterrows():
    try:
        kp = binance.klines(r.sym + "USDT", "1h", "um", end=END_N)["close"]
        fr = binance.funding_rate(r.sym + "USDT", "um", start=(r.t - 24 * H).tz_convert(None), end=(r.t + 80 * H).tz_convert(None))
    except Exception:
        continue
    e, x = r.t + H, r.t + 73 * H
    if kp.index[0] > e or e not in kp.index or x not in kp.index:
        continue
    gross = -(kp[x] / kp[e] - 1) + (btc_p[x] / btc_p[e] - 1)
    fund = fr[(fr.index > e) & (fr.index <= x)].sum() - fb[(fb.index > e) & (fb.index <= x)].sum()   # short cobra rate>0; long BTC paga
    trades.append({"sym": r.sym, "t": r.t, "gross": gross, "funding": fund})
    seg = (-(kp.loc[e:x].pct_change()) + btc_p.loc[e:x].pct_change()).iloc[1:]
    fz = (fr[(fr.index > e) & (fr.index <= x)].reindex(seg.index).fillna(0) - fb[(fb.index > e) & (fb.index <= x)].reindex(seg.index).fillna(0))
    paths[r.sym] = seg + fz
P = pd.DataFrame(trades)
print(f"\n[4] Perps: n={len(P)} | bruto medio {P.gross.mean():+.2%} | funding medio {P.funding.mean():+.3%} "
      f"(min {P.funding.min():+.2%}, max {P.funding.max():+.2%})")
for slip in (0.0, 0.005, 0.01):
    cst = 0.0016 + 2 * slip + 2 * 0.0005
    net = P.gross + P.funding - cst
    by_m = net.groupby(P.t.dt.strftime("%Y-%m")).mean()
    t_m = by_m.mean() / by_m.std(ddof=1) * np.sqrt(len(by_m))
    # Sharpe por base de tiempo: cartera equiponderada horaria; costos aplicados en la hora de entrada y de salida
    hp = pd.concat(paths, axis=1)
    cost = pd.DataFrame(0.0, index=hp.index, columns=hp.columns)
    for c in hp.columns:
        s = hp[c].dropna()
        cost.at[s.index[0], c] -= cst / 2
        cost.at[s.index[-1], c] -= cst / 2
    port = (hp + cost).mean(axis=1, skipna=True)
    full = pd.Series(0.0, index=pd.date_range(port.index.min(), port.index.max(), freq="1h"))
    full.loc[port.index] = port.fillna(0)
    d = (1 + full).resample("1D").prod() - 1
    sh = d.mean() / d.std() * np.sqrt(365)
    pt = net.mean() / net.std() * np.sqrt(len(P) / ((P.t.max() - P.t.min()).days / 365.25))
    print(f"    slip {slip * 1e4:>3.0f} bp/lado: neto medio {net.mean():+.2%} mediana {net.median():+.2%} >0 {(net > 0).mean():.0%} "
          f"peor {net.min():+.1%} p5 {net.quantile(0.05):+.1%} | maxDD cartera {((1 + d).cumprod() / (1 + d).cumprod().cummax() - 1).min():+.1%} | t por mes {t_m:.2f} ({len(by_m)} meses) | Sharpe tiempo {sh:.2f} (con funding) | Sharpe por trade estilo T1 {pt:.2f}")

# 6. Solapamiento con K2-11
d = sources.binance_perp_debuts()
col = next(c for c in d.columns if c.lower() in ("sym", "symbol", "token", "base"))
tcol = next(c for c in d.columns if "debut" in c.lower() or c == "t")
dm = d.assign(base=d[col].astype(str).str.replace("USDT$", "", regex=True), t_perp=pd.to_datetime(d[tcol], utc=True))[["base", "t_perp"]]
ov = T.merge(dm, left_on="sym", right_on="base", how="inner")
ov["lag_h"] = (ov.t_perp - ov.t) / H
print(f"\n[6] Tokens TGE presentes en la lista de debuts de perp de T5: {len(ov)}/{len(T)}; "
      f"debut de perp dentro de [t, t+73h]: {((ov.lag_h >= 0) & (ov.lag_h <= 73)).sum()}; "
      f"debut antes del spot: {(ov.lag_h < 0).sum()}; lags (h): {sorted(ov.lag_h.round(0).tolist())[:15]}")

# 7. ¿Cuántos "TGE" ya cotizaban como perp en Binance antes del spot? (el token ya tenía precio y vol previa)
def perp_first(s):
    try:
        return binance.first_kline_time(s + "USDT", "um", "1h")
    except Exception:
        return pd.NaT
T7 = T.assign(perp0=[perp_first(s) for s in T.sym])
T7["perp_lead_h"] = (T7.t - pd.to_datetime(T7.perp0, utc=True)) / H
pre = T7[T7.perp_lead_h > 7 * 24]
new = T7[~(T7.perp_lead_h > 7 * 24)]
print(f"\n[7] TGE con perp operando > 7 d antes del spot: n={len(pre)} AR {pre.ar.mean():+.2%} | resto (sin historia previa en Binance): n={len(new)} AR {new.ar.mean():+.2%}")
print("    adelanto del perp (días), con historia:", sorted((pre.perp_lead_h / 24).round(0).astype(int).tolist()))
