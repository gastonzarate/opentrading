import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
import t1lib
from harness import battery, verdict
from harness.data import binance

ID, TITLE = "K4-01", "Proximidad de cascada de liquidaciones en Aave v3: densidad de colateral con HF cercano a 1"
users = t1lib.aave_users_top(250)
df = t1lib.aave_user_series(users[:250])
df = df[df["debt_usd"] > 1000]                              # posiciones con deuda real
g = df.groupby("ts")
tot_coll = g["collateral_usd"].sum()
def dens(thr):
    m = (df["hf"] > 1.0) & (df["hf"] <= thr)
    return df[m].groupby("ts")["collateral_usd"].sum().reindex(tot_coll.index).fillna(0.0)
d5, d10 = dens(1 / 0.95), dens(1 / 0.90)                    # HF que llega a 1 con una caida de -5% / -10% del colateral
s5, s10 = d5 / tot_coll, d10 / tot_coll
def z(x, w=90):
    return (x - x.rolling(w, min_periods=45).mean()) / x.rolling(w, min_periods=45).std()
px = binance.klines("ETHUSDT", "1d", "um")["close"]
fr = binance.funding_rate("ETHUSDT")
# la grilla es el 00:00 UTC del dia; el estado se observa en el ultimo bloque <= 00:00 (conocido en ese instante)
common = dict(close=px, horizons=["1D", "2D", "3D"], expected_sign=-1, funding=fr, n_perm=2000, vol_window=30, controls={"tot_coll": np.log(tot_coll), "s10": s10})
rule = lambda s: np.where(s > 1.28, -1, 0)                  # decil alto ~ z>1.28
variants = [
    {"name": "densidad-5pct-z90", "description": "z90d de la fraccion de colateral (de los 250 mayores deudores) con HF en (1, 1.053] (caida de -5% la liquida); short ETH si decil alto", "primary": True,
     "result": battery.continuous(z(s5).dropna(), primary="2D", rule=rule, hold="2D", **common)},
    {"name": "densidad-10pct-z90", "description": "idem con HF<=1.111 (-10%)", "result": battery.continuous(z(s10).dropna(), primary="2D", rule=rule, hold="2D", **common)},
    {"name": "densidad-5pct-USD", "description": "monto USD (log) del colateral en (1,1.053], sin normalizar", "result": battery.continuous(z(np.log1p(d5)).dropna(), primary="2D", rule=rule, hold="2D", **common)},
]
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T1 (apoyo a T4)", data_sources=[
    {"name": "Aave v3 mainnet Pool.getUserAccountData (eth_call historico diario 00:00 UTC) para los 250 mayores deudores + eventos Borrow (eth_getLogs) + Binance ETHUSDT 1d", "url": "https://aave.com/docs/aave-v3/concepts/liquidity-pool",
     "range": f"{tot_coll.index[0]:%Y-%m-%d}..{tot_coll.index[-1]:%Y-%m-%d}", "notes": "Sin subgraph (hosted cerrado, decentralized requiere key); BigQuery logs ~31.7 GB/mes (dry-run) fuera de cupo."}],
    notes="PROXY top-250. Reconstruccion parcial: solo los 250 mayores deudores por volumen acumulado de Borrow en toda la historia (cubre ~76% del volumen de Borrow). SESGO DE SELECCION: el universo se eligio con informacion posterior a la fecha de cada observacion (no point-in-time); el estado HF de cada usuario si es observable en t. La densidad asume que todo el colateral cae junto (-5%/-10%) y no distingue activos. Primaria declarada: densidad 5%, z90d, decil alto (z>1.28), short ETH a 2D. 3 variantes.")
print(doc["verdict"], doc["verdict_reasons"])
