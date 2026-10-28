"""K2-02 — Listing 'teaser-to-trade' gap: long del token en un venue preexistente entre el anuncio de Binance y su apertura.

Datos: anuncios 'Binance Will List …' (CMS público, harness/data/binance_cms.py; catálogo 48, con expected_total) -> símbolo y hora
de publicación (available_at); apertura = primera vela horaria spot USDT de Binance; precios del venue preexistente (MEXC, KuCoin,
Gate o Bybit, el primero que tenga el par; harness/data/altvenues.py, velas 1 h indexadas por su FIN).

Diseño fijado ANTES de mirar resultados:
- Eventos: anuncios cuyo símbolo abre en Binance entre 1 h y 72 h después del anuncio. El token debe haber cotizado en el venue
  alterno antes del anuncio (≥24 velas en las 48 h previas: 'ya preexiste').
- Entrada: cierre de la primera vela del venue alterno cuyo FIN es ≥ la hora del anuncio (nunca dentro de la vela del anuncio).
  Salida: cierre de la última vela cuyo fin es ≤ la apertura de Binance. R = ln(P_salida / P_entrada). expected_sign = +1.
- Placebo (TL, lección de K2-08): COHORTE contemporánea. Para cada evento e, los otros eventos j anunciados a ±20 días de e (la versión 'mismo mes calendario' dejó solo 7 eventos con ≥3 pares: hay ~1 listado/mes con venue alterno; cambio de diseño declarado tras verlo) cuyo par
  tiene velas en la misma ventana [entrada_e, salida_e] y que NO están en su propia ventana de anuncio ([ann_j, apertura_j + 24 h])
  proveen el retorno placebo (media; ≥3 tokens). Retorno anormal A_e = R_e − placebo_e. Test: permutación por cambio de signo
  de A_e (10000), bilateral. OOS 60/40 por fecha. Costo: protocolo 0.08 % RT (Gate/MEXC cobran más; se reporta también 0.4 %).
- Variantes (3): (1) A_e con cohorte ±20d [primaria]; (2) R crudo vs 0 (sin cohorte); (3) solo ventanas ≥3 h.
- Limitaciones declaradas: SESGO DE SUPERVIVENCIA fuerte: solo pares aún listados en los venues alternos (Gate 11/171, MEXC 70, KuCoin 40, Bybit 27
  de cobertura); venue heterogéneo; la hora exacta de apertura se aproxima por la primera vela horaria de Binance; salidas intradía no
  ejecutables sin cuenta en el venue alterno; sin costos de transferencia (la ficha asume cuenta ya fondeada allí).
"""
import re

import _t3 as t
import numpy as np
import pandas as pd
from harness.data import altvenues, binance, binance_cms

SUPPORT = "T3 (apoyo a T5)"
ID, TITLE = "K2-02", "Listing Teaser-to-Trade Gap"
cms = binance_cms.articles(48)
total_cms = binance_cms.expected_total(48)
assert len(cms) == total_cms, (len(cms), total_cms)
cms = cms[cms["title"].str.contains("Binance Will List", case=False)]
rows, drop = [], []
for _, r in cms.iterrows():
    m = re.search(r"\(([A-Z0-9]{2,12})\)", r["title"])
    if not m:
        drop.append((r["title"][:30], "sin símbolo")); continue
    tk = m.group(1)
    try:
        op = binance.first_kline_time(f"{tk}USDT", "spot", "1h")
    except Exception:  # noqa: BLE001
        drop.append((tk, "sin klines Binance")); continue
    gap = (op - r["release"]).total_seconds() / 3600
    if not (1 <= gap <= 72):
        drop.append((tk, "gap fuera de 1-72 h")); continue
    rows.append({"tk": tk, "ann": r["release"], "open": op})
ev = pd.DataFrame(rows).drop_duplicates("tk").reset_index(drop=True)
series, venue = {}, {}
for i, r in ev.iterrows():
    for v in ("mexc", "kucoin", "gate", "bybit"):
        try:
            s = altvenues.hourly(v, r["tk"], r["ann"] - pd.Timedelta("35D"), r["open"] + pd.Timedelta("10D"))
        except Exception:  # noqa: BLE001
            s = None
        if s is None:
            continue
        pre = s[(s.index > r["ann"] - pd.Timedelta("48h")) & (s.index <= r["ann"])]
        if len(pre) >= 24 and (s.index >= r["ann"]).any() and (s.index <= r["open"]).any():
            series[i], venue[i] = s.sort_index(), v
            break
    else:
        drop.append((r["tk"], "sin venue alterno con historia previa"))
rec = []
for i, r in ev.iterrows():
    if i not in series:
        continue
    s = series[i]
    ent = s.index[s.index >= r["ann"]]
    ext = s.index[s.index <= r["open"]]
    if len(ent) == 0 or len(ext) == 0 or ext[-1] <= ent[0]:
        continue
    e0, e1 = ent[0], ext[-1]
    rec.append({"i": i, "tk": r["tk"], "ann": r["ann"], "open": r["open"], "e0": e0, "e1": e1, "L": (e1 - e0).total_seconds() / 3600,
                "R": float(np.log(s[e1] / s[e0])), "venue": venue[i], "month": r["ann"].strftime("%Y-%m")})
E_ = pd.DataFrame(rec).sort_values("ann").reset_index(drop=True)


def placebo(e):
    vals = []
    for _, j in E_[((E_["ann"] - e["ann"]).abs() <= pd.Timedelta("20D")) & (E_["i"] != e["i"])].iterrows():
        sj = series[j["i"]]
        if e["e0"] not in sj.index or e["e1"] not in sj.index:
            continue
        if not (e["e1"] <= j["ann"] or e["e0"] >= j["open"] + pd.Timedelta("24h")):
            continue  # la ventana de e cae en la ventana de anuncio de j
        vals.append(float(np.log(sj[e["e1"]] / sj[e["e0"]])))
    return (float(np.mean(vals)), len(vals)) if len(vals) >= 3 else (np.nan, len(vals))


pl = E_.apply(placebo, axis=1, result_type="expand"); E_["plc"], E_["n_plc"] = pl[0], pl[1]
E_["A"] = E_["R"] - E_["plc"]


def signflip(x, n=10000, seed=0):
    x = np.asarray(x, float); rng = np.random.default_rng(seed)
    obs = x.mean(); cnt = sum(abs((rng.choice([-1, 1], len(x)) * x).mean()) >= abs(obs) - 1e-15 for _ in range(n))
    return float((1 + cnt) / (1 + n))


def result(df, col, plc_col=None, cost=0.0008):
    d = df.dropna(subset=[col]).sort_values("ann").reset_index(drop=True)
    n = len(d)
    if n < 8:
        return {"kind": "event", "error": f"eventos insuficientes (n={n})", "n_events": n, "expected_sign": 1}
    x = d[col].to_numpy(); cut = int(n * 0.6)
    sub = lambda a: {"mean": float(a.mean()), "placebo_mean": 0.0, "p_placebo": signflip(a, 5000, 1), "n": len(a)}  # noqa: E731
    net = x - cost
    yrs = max(1e-9, (d["ann"].iloc[-1] - d["ann"].iloc[0]).days / 365.25)
    return {"kind": "event", "window": ["anuncio", "apertura Binance"], "n_events": n, "n_candidates": int(d["n_plc"].sum()) if "n_plc" in d else n, "expected_sign": 1,
            "mean": float(x.mean()), "placebo_mean": float(d[plc_col].mean()) if plc_col else 0.0, "placebo_sd": float(x.std() / np.sqrt(n)),
            "p_placebo": signflip(x), "p_one_sided": float(1 - (x > 0).mean()), "hit_rate": float((x > 0).mean()), "median": float(np.median(x)),
            "vol_normalized": {"mean": float(np.mean(x / (x.std() or 1))), "placebo_mean": 0.0, "p_placebo": signflip(x / (x.std() or 1), 5000, 2)},
            "oos": {"is": sub(x[:cut]), "oos": {**sub(x[cut:]), "from": str(d["ann"].iloc[cut])}},
            "pnl": {"total": float(net.sum()), "sharpe": float(net.mean() / net.std(ddof=1) * np.sqrt(n / yrs)) if net.std() > 0 else 0.0, "n_trades": n,
                    "max_dd": float(np.min(np.cumsum(net) - np.maximum.accumulate(np.cumsum(net)))), "ann_return": float(net.sum() / yrs), "by_regime": {}},
            "range": [str(d["ann"].iloc[0]), str(d["ann"].iloc[-1])], "mean_window_hours": float(d["L"].mean()), "venues": d["venue"].value_counts().to_dict()}


variants = [
    {"name": "abnormal_vs_cohort", "primary": True, "description": "A_e = R_e − cohorte del mes, sign-flip", "result": result(E_, "A", "plc")},
    {"name": "raw_vs_zero", "description": "R crudo vs 0 (sin cohorte)", "result": result(E_, "R")},
    {"name": "windows_ge_3h", "description": "A_e solo ventanas ≥3 h", "result": result(E_[E_["L"] >= 3], "A", "plc")},
]
res = variants[0]["result"]
cost_hi = (res.get("mean", 0) - 0.004) if "mean" in res else None
t.finalize(ID, TITLE, variants, [
    {"name": "Binance CMS: anuncios 'Binance Will List' (con expected_total)", "url": "https://www.binance.com/bapi/composite/v1/public/cms/article/list/query?type=1&catalogId=48", "range": f"{len(cms)} anuncios de {total_cms} del catálogo"},
    {"name": "Precios horarios en MEXC/KuCoin/Gate/Bybit (APIs públicas)", "url": "https://api.mexc.com/api/v3/klines", "range": f"{len(E_)} eventos con venue alterno"},
    t.src({"name": "Binance spot klines (apertura)", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/"}, t.btc("1d"))],
    notes=(f"Catálogo 48: {len(cms)} 'Binance Will List' de {total_cms} artículos. {len(rows)} con símbolo y apertura 1-72 h tras el anuncio; {len(E_)} con venue alterno e historia previa "
           f"(descartes por motivo: {pd.Series([d[1] for d in drop]).value_counts().to_dict()}); eventos con cohorte ≥3: {int(E_['A'].notna().sum())}. Venues: {E_['venue'].value_counts().to_dict()}. "
           f"Ventana media {E_['L'].mean():.1f} h. Retorno crudo medio {E_['R'].mean():+.4f}; cohorte {E_['plc'].mean():+.4f}. Con costo 0.4 % RT el retorno anormal medio queda {cost_hi if cost_hi is None else round(cost_hi, 4)}. "
           "SESGO DE SUPERVIVENCIA (solo pares aún listados en el venue alterno) y heterogeneidad de venue: ver docstring."),
    tester=SUPPORT)
