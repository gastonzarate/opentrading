"""K4-13 — Withdrawal-Queue Release (ventana de challenge de 7 días, Arbitrum One).

Ficha: docs/research/round3/k4-defi-lag.md §K4-13.
Diseño fijado ANTES de mirar resultados:
- Datos: L2ToL1Tx de ArbSys (0x...64) en Arbitrum One, eth_getLogs desde Nitro (bloque 22 207 817); callvalue = ETH del retiro. Cada
  retiro iniciado se conoce al emitirse (timestamp L2). Solo Arbitrum (OP/Base requieren RPC L2 con rangos de 10 k bloques: no cubiertos).
- Volumen diario D = Σ callvalue de retiros iniciados en el día UTC; z-score del log1p(volumen) vs 30 días previos (conocido al cierre de D).
- Evento: días con z>1, separados >= 2 días (greedy). Ancla = 00:00 UTC de D+7 (el desafío dura ~6.4 d: los retiros iniciados en D
  se liberan durante D+7). Ventana [0h, 24h] sobre ETHUSDT spot 1h; expected_sign=-1 (liberación -> ETH vuelve a L1 -> presión de venta).
  El ancla se conoce con 7 días de antelación (causal).
- Placebo de lag falso (la ficha lo pide): mismos eventos con ancla en D+5 y D+9, [0,24h].
- Variantes (4): D+7 [primaria]; D+5 (lag falso); D+9 (lag falso); continua: z de D-7 como señal de hoy vs ETH 1D/3D, expected -1.
- P&L: short ETH durante la ventana, 0.08 % RT.
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from harness import battery, verdict  # noqa: E402
from harness.data import binance, chain  # noqa: E402

ID, TITLE = "K4-13", "Withdrawal-Queue Release (7d challenge, Arbitrum)"
w = chain.arb_withdrawals()
w = w[w.index >= "2022-10-01"]
daily = w["callvalue_eth"].resample("1D").sum()
daily = daily[daily.index < daily.index[-1]]  # día incompleto fuera
lv = np.log1p(daily)
z = (lv - lv.rolling(30).mean().shift(1)) / lv.rolling(30).std().shift(1)
hi = z[z > 1].dropna()
ev_days, last = [], None
for d in hi.index:
    if last is None or d - last >= pd.Timedelta("2D"):
        ev_days.append(d); last = d
ev_days = pd.DatetimeIndex(ev_days)
px1h = binance.klines("ETHUSDT", "1h", "spot")["close"]
px1d = binance.klines("ETHUSDT", "1d", "spot")["close"]
fr = binance.funding_rate("ETHUSDT", "um")


def anchors(lag):
    a = ev_days + pd.Timedelta(days=lag)
    return a[(a >= px1h.index[0] + pd.Timedelta("7D")) & (a <= px1h.index[-1] - pd.Timedelta("2D"))]


zs = z.dropna().copy(); zs.index = zs.index + pd.Timedelta("1D")           # available_at = fin de D
zlag = zs.copy(); zlag.index = zlag.index + pd.Timedelta("7D")             # misma señal, 7 días después
common = dict(close=px1h, expected_sign=-1, n_placebo=3000, funding=fr)
variants = [
    {"name": "release_d7", "primary": True, "description": f"CAR ETH [0,24h] anclado en D+7 de días con z>1 (n={len(anchors(7))})",
     "result": battery.event(start_off="0h", end_off="24h", events=anchors(7), **common)},
    {"name": "fake_d5", "description": "placebo de lag falso D+5", "result": battery.event(start_off="0h", end_off="24h", events=anchors(5), **common)},
    {"name": "fake_d9", "description": "placebo de lag falso D+9", "result": battery.event(start_off="0h", end_off="24h", events=anchors(9), **common)},
    {"name": "zlag7_cont", "description": "z de volumen de hace 7 días vs ETH 1D/3D",
     "result": battery.continuous(zlag, close=px1d, horizons=["1D", "3D"], primary="1D", expected_sign=-1, n_perm=3000)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
tot = daily.resample("QE").sum().round(0).to_dict()
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T4", data_sources=[
    {"name": "Arbitrum One ArbSys L2ToL1Tx (eth_getLogs, RPC público arb1.arbitrum.io)", "url": "https://docs.arbitrum.io/build-decentralized-apps/arbsys",
     "range": f"{w.index[0]:%Y-%m-%d}..{w.index[-1]:%Y-%m-%d} ({len(w)} retiros, {len(ev_days)} días con z>1)"},
    {"name": "Binance spot ETHUSDT 1h / 1d", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/ETHUSDT/", "range": f"{px1h.index[0]:%Y-%m-%d}..{px1h.index[-1]:%Y-%m-%d}"}],
    notes=f"Solo Arbitrum One. Retiros con callvalue>0 y mensajes sin ETH mezclados; volumen trimestral (ETH): {{k.strftime('%Y-%m'): v for k, v in tot.items()}}".replace("{k.strftime('%Y-%m'): v for k, v in tot.items()}", str({k.strftime('%Y-%m'): v for k, v in tot.items()})))
print(doc["verdict"], doc["verdict_reasons"])
