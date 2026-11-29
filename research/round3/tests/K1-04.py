import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
import t1lib
from harness import battery, verdict
from harness.data import binance

ID, TITLE = "K1-04", "Impulso de liquidaciones forzadas -> reversión por sobre-corrección (COIN-M, muestra parcial)"
sym = "BTCUSD_PERP"
liq = t1lib.cm_liq_hourly(sym)
k = binance.klines(sym, "1h", "cm", start="2023-06-01")
px = k["close"]
liq = liq.reindex(px.index).fillna(0.0)
liq = liq[liq.index >= "2023-06-25 02:00"]
tot = (liq["liq_long"] + liq["liq_short"]).rolling(4).sum()           # notional total 4h
net = (liq["liq_long"] - liq["liq_short"]).rolling(4).sum()
lt = np.log1p(tot)
z = (lt - lt.rolling(720, min_periods=360).mean()) / lt.rolling(720, min_periods=360).std()   # z30d (log) del volumen de liquidaciones
sig = z * np.sign(net)                    # + si dominan longs liquidados (presion vendedora forzada) => se espera rebote (+)
sig = sig.where(z.notna())
vol = np.log(k["volume"].rolling(4).sum())
zv = (vol - vol.rolling(720, min_periods=360).mean()) / vol.rolling(720, min_periods=360).std()
ret4 = np.log(px).diff(4)
placebo = (zv * (-np.sign(ret4))).where(zv.notna())                    # pico de volumen sin liquidacion: reversion del retorno 4h
common = dict(close=px, horizons=["1h", "6h", "24h"], expected_sign=1, n_perm=2000, vol_window=24 * 30, controls={"vol": zv, "ret4": ret4})
rule = lambda s: np.where(s > 2, 1, np.where(s < -2, -1, 0))
variants = [
    {"name": "liq-z30-4h-signado", "description": "z30d del notional de liquidaciones 4h x signo del lado dominante; contrarian; controles: z volumen y ret 4h", "primary": True,
     "result": battery.continuous(sig.dropna(), primary="6h", rule=rule, hold="6h", **common)},
    {"name": "placebo-pico-volumen", "description": "pico de volumen 4h sin mirar liquidaciones, reversion del retorno 4h", "result": battery.continuous(placebo.dropna(), primary="6h", rule=rule, hold="6h", **common)},
    {"name": "liq-magnitud-sin-signo", "description": "solo magnitud (z), expected_sign +1 sobre |ret| no aplica: se testea direccion con signo del retorno 4h previo", "result": battery.continuous((z * (-np.sign(ret4))).where(z.notna()).dropna(), primary="6h", **common)},
]
# ETH COIN-M (misma ventana) y pooled USD
def build(sym2):
    l2 = t1lib.cm_liq_hourly(sym2); k2 = binance.klines(sym2, "1h", "cm", start="2023-06-01"); p2 = k2["close"]
    l2 = l2.reindex(p2.index).fillna(0.0); l2 = l2[l2.index >= "2023-06-25 02:00"]
    t2 = (l2["liq_long"] + l2["liq_short"]).rolling(4).sum(); n2 = (l2["liq_long"] - l2["liq_short"]).rolling(4).sum()
    lt2 = np.log1p(t2); z2 = (lt2 - lt2.rolling(720, min_periods=360).mean()) / lt2.rolling(720, min_periods=360).std()
    return (z2 * np.sign(n2)).where(z2.notna()).dropna(), p2, z2
sig_e, px_e, z_e = build("ETHUSD_PERP")
common_e = {**common, "close": px_e, "controls": {"ret4": np.log(px_e).diff(4)}}
variants.append({"name": "ETHUSD_PERP-liq-z30", "description": "idem primaria en ETH COIN-M (otra serie de liquidaciones en la misma ventana)", "result": battery.continuous(sig_e, primary="6h", rule=rule, hold="6h", **common_e)})
n_ev = int((z > 2).sum()); n_ev_e = int((z_e > 2).sum())
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T1", override=verdict.REFUTED, override_reason=f"REFUTADA por falta de potencia: horas con z>2 BTC n={n_ev}, ETH n={n_ev_e} en 472 dias COIN-M; no es un null limpio. Muestras gratis de Tardis (dia 1 de cada mes) bloqueadas por cuota (HTTP 429 code 277) al intentarlas.", data_sources=[
    {"name": "Tardis.dev muestras gratis dia 1 de cada mes (binance-futures liquidations)", "url": "https://datasets.tardis.dev/v1/binance-futures/liquidations/YYYY/MM/01/BTCUSDT.csv.gz", "range": "no descargado",
                    "notes": "Intento 2026-10-28 22:16 UTC: HTTP 429 code 277 'This account has reached its data transfer limit', retry-after 72972 s (reposicion ~2026-10-29 18:30 UTC). Segundo pase con Tardis pendiente (PR aparte)."},
    {"name": "Binance COIN-M BTCUSD_PERP liquidationSnapshot (diario) + klines 1h", "url": "https://data.binance.vision/?prefix=data/futures/cm/daily/liquidationSnapshot/BTCUSD_PERP/", "range": f"{sig.dropna().index[0]:%Y-%m-%d}..{sig.dropna().index[-1]:%Y-%m-%d}",
     "notes": "Solo COIN-M, 2023-06-25..2024-10-14 (472 dias). UM no tiene liquidationSnapshot en data.binance.vision; allForceOrders de la API esta dado de baja. El snapshot es 1 orden/seg: subestima cascadas."}],
    notes=f"MUESTRA PARCIAL: solo COIN-M BTC, 472 dias, horas con z>2: {n_ev}. Potencia limitada; un null aqui es 'underpowered', no refutacion definitiva (decision del TL). Primaria declarada: z30d de liquidaciones 4h x lado dominante, 6h, contrarian |z|>2. 4 variantes (ETH COIN-M, placebo = pico de volumen sin liquidaciones). Vendors para chequeo cruzado (no comprados): Coinglass liquidation history, Tardis liquidations (muestras dia 1 de cada mes).")
print(doc["verdict"], doc["verdict_reasons"], n_ev)
