import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
from harness import battery, verdict
from harness.data import binance, bybit

ID, TITLE = "K1-11", "Flujo de OI por tipo de margen (inverse/coin-M vs linear/USDT) en Bybit"
START = "2021-01-01"
inv = bybit.open_interest("BTCUSD", "inverse", "4h", start=START)       # USD
lin = bybit.open_interest("BTCUSDT", "linear", "4h", start=START)       # BTC
px = binance.klines("BTCUSDT", "1h", "um")["close"]
px4 = px.reindex(lin.index, method="ffill")
lin_usd = lin * px4
df = pd.concat({"inv": inv, "lin": lin_usd}, axis=1, sort=True).dropna()
df = df[(df > 0).all(axis=1)]
flow = np.log(df["inv"]).diff(6) - np.log(df["lin"]).diff(6)        # 1 dia: crecimiento relativo del OI coin-M
z = (flow - flow.rolling(180).mean()) / flow.rolling(180).std()
share = df["inv"] / (df["inv"] + df["lin"])                          # nivel (#7)
fr = binance.funding_rate("BTCUSDT")
common = dict(close=px, horizons=["1D", "3D", "7D"], expected_sign=-1, funding=fr, n_perm=2000, vol_window=24 * 30, controls={"share": share})
rule = lambda s: np.where(s > 1.5, -1, np.where(s < -1.5, 1, 0))
variants = [
    {"name": "flow-z30-1d", "description": "z30d de dlog(OI inverse) - dlog(OI linear USD), 1 dia; contrarian; control: share (nivel #7)", "primary": True,
     "result": battery.continuous(z.dropna(), primary="3D", rule=rule, hold="3D", **common)},
    {"name": "share-nivel", "description": "nivel del share inverse/(inverse+linear) (#7) como referencia", "result": battery.continuous(share, primary="3D", **common)},
    {"name": "flow-3d", "description": "flujo relativo a 3 dias", "result": battery.continuous(((lambda f: (f - f.rolling(180).mean()) / f.rolling(180).std())(np.log(df['inv']).diff(18) - np.log(df['lin']).diff(18))).dropna(), primary="3D", **common)},
]
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T1", data_sources=[
    {"name": "Bybit v5 open-interest BTCUSD inverse y BTCUSDT linear (4h) + Binance klines 1h", "url": "https://bybit-exchange.github.io/docs/v5/market/open-interest", "range": f"{df.index[0]:%Y-%m-%d}..{df.index[-1]:%Y-%m-%d}"}],
    notes="Solo Bybit (inverse vs linear). El lado Binance coin-M vs USDT-M no se uso: vision metrics solo cubre USDT-M y no hay historia de OI COIN-M gratis. Primaria declarada: flujo relativo 1d (z30d), horizonte 3D, contrarian |z|>1.5. 3 variantes. Partial vs share (nivel #7) reportado en partial_all_controls.")
print(doc["verdict"], doc["verdict_reasons"], len(df))
