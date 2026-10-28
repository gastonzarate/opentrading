"""K4-08 — LST Redemption-Queue Overhang (cola de retiro de Lido).

Ficha: docs/research/round3/k4-defi-lag.md §K4-08.
Diseño fijado ANTES de mirar resultados:
- Datos: eventos WithdrawalRequested y WithdrawalsFinalized del contrato Lido WithdrawalQueueERC721 (0x889e...F9B1), eth_getLogs
  desde el bloque 17 150 000 (Shapella, abr-2023). Cola pendiente (ETH) = Σ pedido - Σ ETH bloqueado en finalizaciones,
  conocida en el timestamp del bloque de cada evento; muestreada cada hora (último valor).
- Señal primaria: z-score 90d (horas) de la cola pendiente. expected_sign=-1 (cola grande -> oferta futura -> retorno ETH negativo).
- Objetivo primario: ETHUSDT spot 1d. Horizontes 1D,3D,5D; primario 3D. Control: funding ETH 7d + vol realizada.
- Regla P&L: z>1 short ETH hold 3D (funding ETH perp).
- Variantes (4): z90 cola [primaria]; z30 de ETH solicitado en el día (flujo); cambio 3d de cola pendiente (z);
  z90 de la cola contra el ratio stETH/ETH (feed Chainlink, 4h) como objetivo (expected_sign=-1).
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from harness import battery, verdict  # noqa: E402
from harness.data import binance, chain  # noqa: E402

ID, TITLE = "K4-08", "LST Redemption-Queue Overhang (Lido)"
rq, fn = chain.lido_withdrawals()
idx = pd.date_range(rq.index[0].ceil("h"), rq.index[-1].ceil("h"), freq="1h", tz="UTC")
cum_req = rq["eth"].resample("1h", label="right", closed="right").sum().reindex(idx, fill_value=0.0).cumsum()
cum_fin = fn["eth_locked"].resample("1h", label="right", closed="right").sum().reindex(idx, fill_value=0.0).cumsum()
queue = (cum_req - cum_fin).clip(lower=0)
z = lambda s, w: (s - s.rolling(w, min_periods=w // 2).mean()) / s.rolling(w, min_periods=w // 2).std()  # noqa: E731
flow24 = cum_req.diff(24)
px = binance.klines("ETHUSDT", "1d", "spot")["close"]
fr = binance.funding_rate("ETHUSDT", "um")
fund7 = fr.rolling(21).mean()
st = chain.chainlink_series("stETH/ETH", "4h")["price"]
rule = lambda s: np.where(s > 1, -1.0, 0.0)  # noqa: E731
common = dict(close=px, horizons=["1D", "3D", "5D"], primary="3D", expected_sign=-1, controls={"eth_funding_7d": fund7}, n_perm=3000)
variants = [
    {"name": "queue_z90", "primary": True, "description": "z90d(2160h) cola pendiente; z>1 short ETH hold 3D",
     "result": battery.continuous(z(queue, 2160).dropna(), rule=rule, hold="3D", funding=fr, **common)},
    {"name": "flow24_z30", "description": "z30d ETH solicitado en 24h", "result": battery.continuous(z(flow24, 720).dropna(), **common)},
    {"name": "dqueue_3d", "description": "cambio 3d de cola (z90 del diff)", "result": battery.continuous(z(queue.diff(72), 2160).dropna(), **common)},
    {"name": "queue_z90_vs_steth_eth", "description": "z90 cola vs ratio stETH/ETH (Chainlink 4h) como objetivo",
     "result": battery.continuous(z(queue, 2160).dropna(), close=st, horizons=["1D", "3D", "5D"], primary="3D", expected_sign=-1, n_perm=3000)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T4", data_sources=[
    {"name": "Lido WithdrawalQueueERC721 WithdrawalRequested/WithdrawalsFinalized (eth_getLogs RPC público)",
     "url": "https://etherscan.io/address/0x889edC2eDab5f40e902b864aD4d7AdE8E412F9B1#events", "range": f"{rq.index[0]:%Y-%m-%d}..{rq.index[-1]:%Y-%m-%d} ({len(rq)} pedidos, {len(fn)} finalizaciones)"},
    {"name": "Chainlink stETH/ETH proxy (eth_call histórico)", "url": "https://data.chain.link/feeds/ethereum/mainnet/steth-eth", "range": f"{st.index[0]:%Y-%m-%d}..{st.index[-1]:%Y-%m-%d}"},
    {"name": "Binance spot ETHUSDT 1d", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/ETHUSDT/1d/", "range": f"{px.index[0]:%Y-%m-%d}..{px.index[-1]:%Y-%m-%d}"},
    {"name": "Binance USDT-M fundingRate ETHUSDT", "url": "https://data.binance.vision/?prefix=data/futures/um/monthly/fundingRate/ETHUSDT/", "range": "2019-11.."}],
    notes="No usa la cola de salida de validadores de la beacon chain (requiere beaconcha.in key); es la cola interna de Lido, el mecanismo directo de redención stETH->ETH. stETH pedido ~ ETH (rebase 1:1).")
print(doc["verdict"], doc["verdict_reasons"])
