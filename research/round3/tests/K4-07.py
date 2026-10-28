"""K4-07 — Cross-Oracle Divergence (Pyth on-chain vs Chainlink) -> ETH.

Ficha: docs/research/round3/k4-defi-lag.md §K4-07.
Fuentes intentadas: Pyth Hermes /v2/updates/price/{t} -> 401 unauthorized (exige API key desde 2026-08-26); Pyth Benchmarks
/v1/updates/price -> 401; shim TradingView de Benchmarks -> 404; Redstone API pública -> solo 30 días. Alternativa usada: los eventos
on-chain PriceFeedUpdate del contrato Pyth en Ethereum (publishTime + precio de cada pull) = la historia pública del feed.
Diseño fijado ANTES de mirar resultados:
- Datos: PriceFeedUpdate(id=ETH/USD) en 0x4305...69C6 desde el bloque 17 000 000 (eth_getLogs). Cada evento se conoce en el
  bloque del pull (available_at = timestamp del bloque, NO el publishTime del precio). En ese mismo bloque se lee Chainlink ETH/USD
  (latestRoundData). div = (Pyth - Chainlink)/Chainlink.
- Se remuestrea a 1 h con la última observación (max_age 2 h). SESGO a declarar: los pulls ocurren cuando hay actividad/volatilidad.
- Objetivo: ETHUSDT spot 1h. expected_sign=+1 (el feed rápido, Pyth, lidera). Horizontes 1H,2H,4H; primario 2H.
- Controles: gap spot-oráculo (K4-05: (spot-CL)/CL) y retorno 1h previo (aporte marginal sobre tener el spot) + vol realizada.
- Variantes (3): div [primaria]; div solo si |div|>0.1 %; |div| (magnitud) vs |retorno| (volatilidad).
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from harness import battery, verdict  # noqa: E402
from harness.cache import cached_frame  # noqa: E402
from harness.data import binance, chain  # noqa: E402

ID, TITLE = "K4-07", "Cross-Oracle Divergence (Pyth vs Chainlink)"
PYTH = "0x4305FB66699C3B2702D4d05CF36551390A4c69C6"
FEED = "0xff61491a931112ddf1bd8147cd1b641375f79f5825126d665480874634fd0ace"
T = chain.topic("PriceFeedUpdate(bytes32,uint64,int64,uint64)")
lg = chain.get_logs(PYTH, T, 17_000_000, None, "pyth_ethusd_pricefeedupdate", topics_extra=(FEED,), sub_chunk=50_000)
w = lg["data"].map(chain.hex_words)
lg["pub"] = pd.to_datetime(w.map(lambda x: x[0]), unit="s", utc=True)
lg["pyth"] = w.map(lambda x: chain.signed(x[1])) / 1e8
lg["ts"] = chain.block_ts(lg["block"]).array
lg = lg.dropna(subset=["ts"]).drop_duplicates("block", keep="last").set_index("ts").sort_index()
lg = lg[lg.pyth > 0]


def fetch_cl():
    CL = chain.CHAINLINK["ETH/USD"][0]
    res = chain.eth_call_batch([(CL, "0xfeaf968c", int(b)) for b in lg["block"]])
    return pd.DataFrame({"block": lg["block"].to_numpy(), "cl": [chain.word(r, 1) / 1e8 for r in res]}, index=lg.index)
cl = cached_frame("eth_call", f"k407_chainlink_at_pyth_blocks_{len(lg)}", fetch_cl, ttl=None, meta={"url": "eth_call latestRoundData @ pyth update blocks"})
lg["cl"] = cl["cl"].to_numpy()
lg = lg[lg.cl > 0]
div_ev = ((lg["pyth"] - lg["cl"]) / lg["cl"])
px = binance.klines("ETHUSDT", "1h", "spot")["close"]
hours = pd.date_range(lg.index[0].ceil("h"), px.index[-1], freq="1h")
div = div_ev.reindex(div_ev.index.union(hours)).ffill().reindex(hours)
age = pd.Series(hours, index=hours) - pd.Series(div_ev.index, index=div_ev.index).reindex(div_ev.index.union(hours)).ffill().reindex(hours)
div = div.where(age <= pd.Timedelta("2h")).dropna()
clh = lg["cl"].reindex(lg.index.union(hours)).ffill().reindex(hours)
gap_spot = ((px.reindex(hours) - clh) / clh)
ret1 = np.log(px).diff()
r1 = np.log(px).diff().abs()
common = dict(close=px, horizons=["1H", "2H", "4H"], primary="2H", expected_sign=1, controls={"spot_gap": gap_spot, "ret_prev_1h": ret1}, n_perm=3000, vol_window=168)
variants = [
    {"name": "div", "primary": True, "description": "(Pyth-Chainlink)/Chainlink en el último pull (<=2h), remuestreado 1h",
     "result": battery.continuous(div, **common)},
    {"name": "div_thr", "description": "div solo si |div|>0.1 % (si no 0)", "result": battery.continuous(div.where(div.abs() > 0.001, 0.0), **common)},
    {"name": "absdiv_vs_absret", "description": "|div| vs |retorno| futuro (volatilidad)",
     "result": battery.continuous(div.abs(), close=px, horizons=["1H", "2H", "4H"], primary="2H", expected_sign=1, n_perm=3000, vol_window=168)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T4", data_sources=[
    {"name": "Pyth on-chain PriceFeedUpdate ETH/USD (Ethereum, eth_getLogs RPC público)", "url": "https://etherscan.io/address/0x4305FB66699C3B2702D4d05CF36551390A4c69C6#events",
     "range": f"{lg.index[0]:%Y-%m-%d}..{lg.index[-1]:%Y-%m-%d} ({len(lg)} updates)"},
    {"name": "Chainlink ETH/USD proxy latestRoundData (eth_call en los bloques de pull)", "url": "https://data.chain.link/feeds/ethereum/mainnet/eth-usd", "range": "mismo"},
    {"name": "Pyth Hermes (histórico: 401 sin key)", "url": "https://hermes.pyth.network/docs/", "range": "no accesible"},
    {"name": "Binance spot ETHUSDT 1h", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/ETHUSDT/1h/", "range": f"{px.index[0]:%Y-%m-%d}..{px.index[-1]:%Y-%m-%d}"}],
    notes="Observaciones solo en pulls (~20/día): muestreo endógeno a la actividad. Pyth on-chain no es el feed continuo de baja latencia; es el precio pulleado por algún protocolo.")
print(doc["verdict"], doc["verdict_reasons"])
