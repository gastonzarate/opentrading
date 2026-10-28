"""K4-21 — DAI/sDAI Savings-Rate (DSR) Regime.

Ficha: docs/research/round3/k4-defi-lag.md §K4-21.
Diseño fijado ANTES de mirar resultados:
- Datos: MakerDAO/Sky Pot.dsr() (0x197E...7cf7) vía eth_call histórico cada 6 h desde 2022-06; APR = dsr^(31 536 000) - 1.
  Un cambio se detecta en la primera marca (6 h) posterior a su ejecución on-chain => available_at conservador (<= 6 h de retraso).
  Solo se usa la ejecución del spell (no las votaciones previas que anticipan el cambio): test causal y conservador.
- Primaria (continua, on_update): signal = ΔAPR del DSR en cada cambio (puntos porcentuales), objetivo BTCUSDT spot 1d,
  expected_sign=-1 (sube DSR -> risk-off). Horizontes 2D,5D,7D; primario 5D.
- Variantes (3): ΔAPR continuo on_update [primaria]; event-study subidas ([0,5d], expected -1); event-study bajadas ([0,5d], expected +1).
- SUB-POWERED: ~29 cambios en total.
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from harness import battery, verdict  # noqa: E402
from harness.data import binance, chain  # noqa: E402

ID, TITLE = "K4-21", "DAI/sDAI Savings-Rate (DSR) Regime"
POT = "0x197E90f9FAD81970bA7976f33CbD77088E5D7cf7"
d = chain.call_series("maker_pot_dsr", POT, chain.topic("dsr()")[:10], "6h", "2022-06-01")
apr = d["raw"].map(lambda r: (chain.word(r, 0) / 1e27) ** 31536000 - 1).round(5)
dd = apr.diff().dropna()
chg = dd[dd.abs() > 1e-5]
chg = chg[chg.index >= "2023-01-01"] if (chg.index >= "2023-01-01").any() else chg
up, dn = pd.DatetimeIndex(chg[chg > 0].index), pd.DatetimeIndex(chg[chg < 0].index)
px1d = binance.klines("BTCUSDT", "1d", "spot")["close"]
px1h = binance.klines("BTCUSDT", "1h", "spot")["close"]
variants = [
    {"name": "dapr_cont", "primary": True, "description": "ΔAPR DSR en cada cambio (on_update) vs BTC 2D/5D/7D, expected -1",
     "result": battery.continuous(chg * 100, close=px1d, horizons=["2D", "5D", "7D"], primary="5D", expected_sign=-1, decision="on_update", n_perm=5000)},
    {"name": "ev_up", "description": f"event-study subidas de DSR (n={len(up)}) [0,5d], expected -1",
     "result": battery.event(px1h, up, "0h", "120h", expected_sign=-1, n_placebo=3000)},
    {"name": "ev_down", "description": f"event-study bajadas de DSR (n={len(dn)}) [0,5d], expected +1",
     "result": battery.event(px1h, dn, "0h", "120h", expected_sign=1, n_placebo=3000)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T4", data_sources=[
    {"name": "MakerDAO/Sky Pot.dsr() (eth_call histórico, RPC público mevblocker)", "url": "https://etherscan.io/address/0x197E90f9FAD81970bA7976f33CbD77088E5D7cf7",
     "range": f"{chg.index[0]:%Y-%m-%d}..{chg.index[-1]:%Y-%m-%d} ({len(chg)} cambios: {len(up)} subidas, {len(dn)} bajadas)"},
    {"name": "Binance spot BTCUSDT 1h / 1d", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/BTCUSDT/", "range": f"{px1h.index[0]:%Y-%m-%d}..{px1h.index[-1]:%Y-%m-%d}"}],
    notes="REFUTADA por falta de potencia (n=28 cambios; solo aparece en solapado). SUB-POWERED (n<=~30 cambios, ejecuciones semanales de spells). Se usa la hora de ejecución (marca de 6 h), no el voto previo; el posible edge de anticiparse al voto de gobernanza no se testea aquí (ver K4-24).")
print(doc["verdict"], doc["verdict_reasons"])
