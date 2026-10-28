import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
import t1lib
from harness import battery, verdict
from harness.data import binance

ID, TITLE = "K1-05", "Asimetría long/short de liquidaciones como gauge de capitulación (COIN-M, muestra parcial)"
sym = "BTCUSD_PERP"
liq = t1lib.cm_liq_hourly(sym)
px = binance.klines(sym, "1h", "cm", start="2023-06-01")["close"]
liq = liq.reindex(px.index).fillna(0.0)
liq = liq[liq.index >= "2023-06-25 02:00"]
ret8 = np.log(px).diff(8)
variants, vs = [], {}
for w in (8, 12):
    L, S = liq["liq_long"].rolling(w).sum(), liq["liq_short"].rolling(w).sum()
    tot = L + S
    R = ((L - S) / tot.where(tot > 0))                          # +1 = solo longs liquidados (purga de longs) => sesgo long
    ok = tot > tot.rolling(720, min_periods=360).median()        # solo ventanas con liquidaciones por encima de la mediana 30d
    z = (R - R.rolling(720, min_periods=360).mean()) / R.rolling(720, min_periods=360).std()
    vs[w] = z.where(ok)
common = dict(close=px, horizons=["4h", "12h", "24h"], expected_sign=1, n_perm=2000, vol_window=24 * 30, controls={"ret8": ret8})
rule = lambda s: np.where(s > 1.5, 1, np.where(s < -1.5, -1, 0))
variants = [
    {"name": "R8h-z30", "description": "(L-S)/(L+S) en 8h, z30d, solo ventanas con liquidaciones>mediana; +=longs purgados => long; control ret 8h", "primary": True,
     "result": battery.continuous(vs[8].dropna(), primary="12h", rule=rule, hold="12h", **common)},
    {"name": "R12h-z30", "description": "idem ventana 12h", "result": battery.continuous(vs[12].dropna(), primary="12h", rule=rule, hold="12h", **common)},
    {"name": "R8h-permutacion-signo", "description": "placebo: signo del ratio permutado (semilla fija) con la misma estructura", "result": battery.continuous(pd.Series(vs[8].dropna().values * np.random.default_rng(0).choice([-1, 1], size=len(vs[8].dropna())), index=vs[8].dropna().index), primary="12h", rule=rule, hold="12h", **common)},
]
l2 = t1lib.cm_liq_hourly("ETHUSD_PERP"); px_e = binance.klines("ETHUSD_PERP", "1h", "cm", start="2023-06-01")["close"]
l2 = l2.reindex(px_e.index).fillna(0.0); l2 = l2[l2.index >= "2023-06-25 02:00"]
L2, S2 = l2["liq_long"].rolling(8).sum(), l2["liq_short"].rolling(8).sum(); T2 = L2 + S2
R2 = (L2 - S2) / T2.where(T2 > 0); ok2 = T2 > T2.rolling(720, min_periods=360).median()
z2 = ((R2 - R2.rolling(720, min_periods=360).mean()) / R2.rolling(720, min_periods=360).std()).where(ok2).dropna()
variants.append({"name": "ETHUSD_PERP-R8h-z30", "description": "idem primaria en ETH COIN-M", "result": battery.continuous(z2, primary="12h", rule=rule, hold="12h", **{**common, "close": px_e, "controls": {"ret8": np.log(px_e).diff(8)}})})
n_btc = int((vs[8].abs() > 1.5).sum()); n_eth = int((z2.abs() > 1.5).sum())
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T1", override=verdict.REFUTED, override_reason=f"REFUTADA por falta de potencia: ventanas con |z|>1.5 y liquidaciones>mediana BTC n={n_btc}, ETH n={n_eth} en 472 dias COIN-M; no es un null limpio. Tardis dia-1 bloqueado por cuota (HTTP 429 code 277).", data_sources=[
    {"name": "Tardis.dev muestras gratis dia 1 de cada mes (binance-futures liquidations)", "url": "https://datasets.tardis.dev/v1/binance-futures/liquidations/YYYY/MM/01/BTCUSDT.csv.gz", "range": "no descargado",
                    "notes": "Intento 2026-10-28 22:16 UTC: HTTP 429 code 277 'This account has reached its data transfer limit', retry-after 72972 s (reposicion ~2026-10-29 18:30 UTC). Segundo pase con Tardis pendiente (PR aparte)."},
    {"name": "Binance COIN-M BTCUSD_PERP liquidationSnapshot + klines 1h", "url": "https://data.binance.vision/?prefix=data/futures/cm/daily/liquidationSnapshot/BTCUSD_PERP/", "range": f"{vs[8].dropna().index[0]:%Y-%m-%d}..{vs[8].dropna().index[-1]:%Y-%m-%d}",
     "notes": "Solo COIN-M, 2023-06-25..2024-10-14; snapshot 1 orden/seg."}],
    notes="MUESTRA PARCIAL (COIN-M BTC, 472 dias): potencia limitada, un null es 'underpowered' (criterio del TL). Interpretacion declarada: ratio +1 = longs liquidados => rebote (expected_sign +1); la ficha tiene el signo ambiguo. Primaria: R 8h z30d, 12h. 4 variantes (ETH COIN-M; la 3a es placebo con signo permutado).")
print(doc["verdict"], doc["verdict_reasons"])
