import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
import t1lib
from harness import verdict
from harness.data import binance

ID, TITLE = "K1-21", "Beta de funding: residual idiosincrático del funding de la alt vs BTC"
alts = t1lib.ALTS
fb = binance.funding_rate("BTCUSDT"); fb = fb[fb.index.minute == 0]
FA = pd.concat({a: binance.funding_rate(a) for a in alts}, axis=1, sort=True)
FA = FA[FA.index.minute == 0]
cl = pd.concat({a: binance.klines(a, "1h", "um")["close"] for a in alts}, axis=1, sort=True)
btc = binance.klines("BTCUSDT", "1h", "um")["close"]
W = 90      # 30 dias de settlements
res = pd.DataFrame(index=FA.index, columns=alts, dtype=float)
for a in alts:
    y, x = FA[a], fb.reindex(FA.index)
    cov = y.rolling(W).cov(x); var = x.rolling(W).var()
    beta = cov / var; alpha = y.rolling(W).mean() - beta * x.rolling(W).mean()
    e = y - (alpha + beta * x)                     # residual: usa coef de la ventana que incluye t (todo pasado o presente)
    res[a] = (e - e.rolling(W).mean()) / e.rolling(W).std()
rv = np.log(cl).diff().rolling(24 * 30).std().reindex(res.index, method="ffill")
ret24 = np.log(cl).diff(24).reindex(res.index, method="ffill")
lvl = ((FA - FA.rolling(W).mean()) / FA.rolling(W).std())
common = dict(closes=cl, step="8h", expected_sign=-1, rv=rv, regime_close=btc, n_perm=1000, funding=FA)
variants = [
    {"name": "resid-z30-1d", "description": "z30d del residual de funding (alt vs BTC, ventana 30d); long bajo / short alto, 1D no solapado", "primary": True,
     "result": t1lib.panel_continuous(res, horizon_steps=3, **common)},
    {"name": "resid-z30-3d", "description": "idem, horizonte 3D", "result": t1lib.panel_continuous(res, horizon_steps=9, **common)},
    {"name": "nivel-z30-1d", "description": "control: z30d del NIVEL de funding de la alt (cross-section #6-v5)", "result": t1lib.panel_continuous(lvl, horizon_steps=3, **common)},
    {"name": "resid-menos-nivel", "description": "residual ortogonalizado al nivel (resid - nivel), 1D", "result": t1lib.panel_continuous(res - lvl, horizon_steps=3, **common)},
]
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T1", override=verdict.REFUTED, override_reason="Redundante con el nivel de funding (#6-v5): resid-nivel IC +0.008, p=0.31; Bonferroni 0.17 (4 variantes); P&L negativo con y sin funding. El DEBIL-REAL automatico salia de p=0.042 sin ajustar (propuesta de R, review/K1-21_check.py, 45cbbc4; aceptada por el TL).", data_sources=[
    {"name": "Binance UM fundingRate + klines 1h de BTC y 8 alts", "url": "https://data.binance.vision/?prefix=data/futures/um/monthly/fundingRate/", "range": f"{res.dropna(how='all').index[0]:%Y-%m-%d}..{res.index[-1]:%Y-%m-%d}"}],
    notes="Universo: ETH, SOL, BNB, XRP, DOGE, ADA, LINK, AVAX (8 alts; el ficha pedia 15-20, limitado por tiempo/historia). Bateria cross-seccional propia (t1lib.panel_continuous): IC de Spearman por fecha entre alts, no solapado cada 3 settlements, p oficial por bootstrap por bloques de fechas sobre la serie de IC por fecha (p de permutacion dentro de fecha guardado como p_within_date_perm), OOS 60/40, parcial por rango de vol realizada, P&L L/S por rank con funding (3 liquidaciones diarias por activo). Primaria declarada: resid-z30-1d. 4 variantes. Solo 8 activos por fecha: potencia limitada. Costo L/S = 0.16% RT por rebalanceo (2 patas, regla del TL). Sesgo de supervivencia: el universo (ETH, SOL, BNB, XRP, DOGE, ADA, LINK, AVAX) se eligio con informacion de hoy (activos liquidos hoy); no se armo universo point-in-time; los activos listados despues entran cuando tienen historia. Lectura: IC -0.016 (p=0.042 sin ajustar, 0.17 con Bonferroni), costos lo anulan; el residual NO agrega sobre el nivel de funding (nivel IC -0.024 p=0.008; resid-menos-nivel IC +0.008 p=0.31), asi que es #6-v5 con otro nombre.")
print(doc["verdict"], doc["verdict_reasons"])
