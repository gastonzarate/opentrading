"""K4-05 — Oracle-Spot Staleness Gap (Chainlink ETH/USD vs Binance ETHUSDT spot).

Ficha: docs/research/round3/k4-defi-lag.md §K4-05.
Diseño fijado ANTES de mirar resultados:
- Datos: Chainlink ETH/USD proxy (0x5f4e...8419) latestRoundData vía eth_call histórico en el último bloque <= cada hora UTC
  (RPC público); precio spot = close de la vela 1h de Binance que termina en esa marca (mismo instante).
- Señal primaria: gap = (oráculo - spot)/spot, conocido en la marca. Mecanismo: el spot es la realidad y el oráculo
  está congelado, así que el retorno forward sigue el signo de (spot - oráculo) = -gap -> expected_sign=-1.
- Objetivo: ETHUSDT spot 1h. Horizontes 1H,2H,4H; primario 2H (ficha 1-4 h).
- Controles: retorno de la hora previa (ficha: parcializar por retorno reciente) + vol realizada.
- Regla P&L: |gap| > 0.3% -> posición contra el gap (spot - oráculo), hold 2H.
- Variantes (4): gap [primaria]; gap solo si age>600 s; gap*log1p(age); |gap|>0.3% como binario firmado.
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402
from harness import battery, verdict  # noqa: E402
from harness.data import binance, chain  # noqa: E402

ID, TITLE = "K4-05", "Oracle-Spot Staleness Gap"
cl = chain.chainlink_series("ETH/USD", "1h")
px = binance.klines("ETHUSDT", "1h", "spot")["close"]
gap = ((cl["price"] - px.reindex(cl.index)) / px.reindex(cl.index)).dropna()
age = cl["age_s"].reindex(gap.index)
ret1 = np.log(px).diff()
rule = lambda s: np.where(s.abs() > 0.003, -np.sign(s), 0.0)  # noqa: E731
common = dict(close=px, horizons=["1H", "2H", "4H"], primary="2H", expected_sign=-1, controls={"ret_prev_1h": ret1}, n_perm=3000, vol_window=168)
variants = [
    {"name": "gap", "primary": True, "description": "(oráculo-spot)/spot; |gap|>0.3% contra el gap, hold 2H",
     "result": battery.continuous(gap, rule=rule, hold="2H", **common)},
    {"name": "gap_if_stale", "description": "gap solo si age>600 s (si no, 0)", "result": battery.continuous(gap.where(age > 600, 0.0), **common)},
    {"name": "gap_x_logage", "description": "gap*log1p(age s)", "result": battery.continuous(gap * np.log1p(age), **common)},
    {"name": "gap_sign_thr", "description": "signo(gap) si |gap|>0.3%", "result": battery.continuous(np.sign(gap).where(gap.abs() > 0.003, 0.0), **common)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T4", data_sources=[
    {"name": "Chainlink ETH/USD proxy latestRoundData (eth_call histórico, RPC público mevblocker)",
     "url": "https://data.chain.link/feeds/ethereum/mainnet/eth-usd", "range": f"{gap.index[0]:%Y-%m-%d}..{gap.index[-1]:%Y-%m-%d} (cada 1h)"},
    {"name": "Binance spot ETHUSDT 1h", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/ETHUSDT/1h/", "range": f"{px.index[0]:%Y-%m-%d}..{px.index[-1]:%Y-%m-%d}"}],
    notes="Señal invertida = reversión intrahoraria genérica del spot (componente stale IC +0.029; basis/USDT +0.010 n.s.); no es candidata nueva. Descomposición de R en review/T4_rerun.py (commit 8ff3183). Muestreo horario (no por evento AnswerUpdated): la parte sub-minuto del mecanismo no se testea (research-only). Se mide el estado 'DeFi rezagado'.")
print(doc["verdict"], doc["verdict_reasons"])
