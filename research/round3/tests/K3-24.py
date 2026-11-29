import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
from harness import battery, verdict
from harness.data import binance

ID, TITLE = "K3-24", "Asimetría del funding por slot de settlement / sesión (reversión 1-8h)"
sym = "BTCUSDT"
px = binance.klines(sym, "1h", "um")["close"]
fr = binance.funding_rate(sym)
fr = fr[fr.index.minute == 0]
slot = fr.index.hour
# z del funding contra su propio slot (30 liquidaciones previas del mismo slot = 30 dias): causal
zs = pd.Series(np.nan, index=fr.index)
for h in (0, 8, 16):
    s = fr[slot == h]
    zs[slot == h] = ((s - s.rolling(30).mean().shift(1)) / s.rolling(30).std().shift(1)).values
zs = zs.dropna()
common = dict(close=px, horizons=["1h", "4h", "8h"], expected_sign=-1, funding=fr, n_perm=2000, vol_window=24 * 30, max_age="30min")
rule = lambda s: np.where(s > 1, -1, np.where(s < -1, 1, 0))
variants = [{"name": "todos-slots-z30", "description": "z del funding vs su slot (30d), contrarian tras el slot, 8h", "primary": True,
             "result": battery.continuous(zs, primary="8h", rule=rule, hold="8h", **common)}]
for h, name in ((0, "slot-00UTC-cierre-asia"), (8, "slot-08UTC-apertura-EU"), (16, "slot-16UTC-apertura-US")):
    variants.append({"name": name, "description": f"solo slot {h:02d} UTC", "result": battery.continuous(zs[zs.index.hour == h], primary="8h", rule=rule, hold="8h", **common)})
# placebo: la misma z en horas sin settlement (z de ayer a las 04/12/20): usa max_age amplia, evalua en esas horas
idx = px.index[px.index.hour.isin([4, 12, 20])]
plac = zs.reindex(zs.index.union(idx)).ffill().reindex(idx)
variants.append({"name": "placebo-04-12-20", "description": "mismo z (ultimo liquidado) evaluado en 04/12/20 UTC", "result": battery.continuous(plac, primary="8h", **{**common, "max_age": None})})
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T1", data_sources=[{"name": "Binance UM fundingRate + klines 1h", "url": "https://data.binance.vision/?prefix=data/futures/um/monthly/fundingRate/BTCUSDT/", "range": f"{zs.index[0]:%Y-%m-%d}..{zs.index[-1]:%Y-%m-%d}"}],
    notes="Primaria declarada: BTCUSDT, z30d por slot, todos los slots, contrarian a 8h, regla |z|>1. 5 variantes (slots por separado = prueba de asimetria por sesion, y placebo en horas sin marca). Lectura: parcialmente nivel de funding (IC parcial -0.023 controlando nivel y vol, p=0.045, re-corrida independiente de R en review/T1_rerun.py, commit a866ef0); decae en OOS (IS -0.050, OOS -0.001); placebo en horas sin settlement -0.020 (p=0.08); solo el slot 16 UTC es significativo por separado. Util como feature, no como edge.")
print(doc["verdict"], doc["verdict_reasons"])
