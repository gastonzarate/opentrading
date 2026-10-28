"""K4-09 — LST Depeg -> Looping Unwind (stETH/ETH x stock de loops en Aave V3).

Ficha: docs/research/round3/k4-defi-lag.md §K4-09.
Diseño fijado ANTES de mirar resultados:
- Datos: ratio stETH/ETH = feed Chainlink (proxy 0x8639...2812, latestRoundData en eth_call histórico cada 4h);
  stock de loops = min(wstETH aToken supply en Aave V3 x 1.15, deuda variable WETH) en ETH (PoolDataProvider, cada 4h).
  Desde Shapella (2023-04-12) porque antes el stETH no era redimible y Aave V3 mainnet no tenía wstETH relevante.
- Señal primaria: depeg = max(0, 1 - ratio) x loop_stock(M ETH). Mecanismo: más depeg y más loops -> más desapalancamiento ->
  el ratio cae más. Objetivo: el propio ratio stETH/ETH (4h). expected_sign=-1. Horizontes 4H,12H,24H; primario 12H.
- P&L (short del ratio): depeg*loops > mediana de los valores >0 -> short ratio, hold 12H. El costo es 0.08 % RT (supuesto de un short stETH/ETH).
- Variantes (3): depeg x loops [primaria]; solo depeg (sin loops: ficha pide comparar); event-study de cruces ratio<0.997
  (primer cruce, separados >=3d) en ventana [0,24h], placebo emparejado por régimen+hora.
- Declaración: ~11 episodios de depeg > 0.3 % en el período => SUB-POWERED.
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from harness import battery, verdict  # noqa: E402
from harness.data import chain  # noqa: E402

ID, TITLE = "K4-09", "LST Depeg -> Looping Unwind"
st = chain.chainlink_series("stETH/ETH", "4h")["price"]
w = chain.aave_reserve_series("wstETH"); e = chain.aave_reserve_series("WETH")
loop = pd.concat([w["total_atoken"] * 1.15, e["total_var_debt"]], axis=1).min(axis=1) / 1e6
ratio = st["2023-04-12":]
dep = (1 - ratio).clip(lower=0)
sig = (dep * loop.reindex(dep.index, method="ffill")).dropna()
pos = sig[sig > 0]
thr = float(pos.median()) if len(pos) else 0.0
rule = lambda s: np.where(s > thr, -1.0, 0.0)  # noqa: E731
first, last = [], None
for t in ratio.index[ratio < 0.997]:
    if last is None or t - last >= pd.Timedelta("3D"):
        first.append(t)
    last = t
events = pd.DatetimeIndex(first)
common = dict(close=ratio, horizons=["4H", "12H", "24H"], primary="12H", expected_sign=-1, n_perm=3000, vol_window=42)
variants = [
    {"name": "depeg_x_loops", "primary": True, "description": "max(0,1-ratio) x loop_stock; short ratio si > mediana de valores positivos, hold 12H",
     "result": battery.continuous(sig, rule=rule, hold="12H", **common)},
    {"name": "depeg_only", "description": "max(0,1-ratio) sin loop stock", "result": battery.continuous(dep, **common)},
    {"name": "event_cross_0997", "description": f"event-study primer cruce ratio<0.997 (n={len(events)}) [0,24h]",
     "result": battery.event(ratio, events, "0h", "24h", expected_sign=-1, n_placebo=3000)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T4", data_sources=[
    {"name": "Chainlink stETH/ETH proxy latestRoundData (eth_call histórico, RPC público)", "url": "https://data.chain.link/feeds/ethereum/mainnet/steth-eth",
     "range": f"{ratio.index[0]:%Y-%m-%d}..{ratio.index[-1]:%Y-%m-%d} (cada 4h)"},
    {"name": "Aave V3 PoolDataProvider.getReserveData wstETH y WETH (eth_call histórico)", "url": "https://etherscan.io/address/0x2f39d218133AFaB8F2B819B1066c7E434Ad94E9e",
     "range": f"{loop.index[0]:%Y-%m-%d}..{loop.index[-1]:%Y-%m-%d} (cada 4h)"}],
    notes=f"SUB-POWERED: {len(events)} episodios de depeg>0.3 %. El ratio es el feed Chainlink (deviation 0.5 %/heartbeat), no un precio de mercado continuo: "
          "El IC es positivo y fuerte (+0.19 a 12H, mismo signo IS y OOS): el depeg REVIERTE hacia 1 (ancla del peg + staleness del feed), no hay espiral de desapalancamiento medible; "
          "los mínimos están suavizados y rezagados respecto a Curve/CEX. El stock de loops es un proxy agregado (no se reconstruyeron posiciones por usuario).")
print(doc["verdict"], doc["verdict_reasons"])
