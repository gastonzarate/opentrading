"""K3-25 — Triple-Witching Spillover (3er viernes de mar/jun/sep/dic -> vol de BTC).

Ficha: docs/research/round3/k3-calendario-crossasset.md §K3-25.
Diseño fijado ANTES de mirar resultados:
- Eventos: 3er viernes de mar/jun/sep/dic, 2018-2026 (calendario público, conocido de antemano).
- Medida: movimiento absoluto realizado de BTC = suma de |ret 1h| en la ventana (pseudo-precio
  abs_proxy; la 'CAR' es esa suma). Hipótesis: mayor que en días comparables (expected_sign=+1).
- Primaria: ventana [0h,+24h] desde el viernes 00:00 UTC (sesión de EE.UU. incluida), placebo de
  5000 fechas emparejadas por régimen (200dMA), hora y DÍA DE SEMANA (viernes comunes).
- Variantes: [0h,48h]; sin emparejar día de semana; ventana sesión US [13h,21h].
- Sin P&L (no es direccional): el veredicto máximo es DÉBIL-REAL (feature de régimen de vol).
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import pandas as pd  # noqa: E402
from _t2util import abs_proxy, third_friday  # noqa: E402

from harness import battery, verdict  # noqa: E402
from harness.data import binance  # noqa: E402

ID, TITLE = "K3-25", "Triple-Witching Spillover (equities -> vol BTC)"
px = binance.klines("BTCUSDT", "1h", "spot")["close"]
ev = pd.DatetimeIndex([third_friday(y, m) for y in range(2018, 2027) for m in (3, 6, 9, 12)])
ev = ev[(ev >= px.index[0] + pd.Timedelta("48h")) & (ev <= px.index[-1] - pd.Timedelta("48h"))]
ap = abs_proxy(px)
daily = px.resample("1D").last().dropna()
common = dict(close=ap, events=ev, expected_sign=1, n_placebo=5000, trade=False, regime_close=daily)
variants = [
    {"name": "d0_24h_wd", "primary": True, "description": "[0,24h], placebo régimen+hora+weekday",
     "result": battery.event(start_off="0h", end_off="24h", match=("regime", "hour", "weekday"), **common)},
    {"name": "d0_48h_wd", "description": "[0,48h], placebo régimen+hora+weekday",
     "result": battery.event(start_off="0h", end_off="48h", match=("regime", "hour", "weekday"), **common)},
    {"name": "d0_24h", "description": "[0,24h], placebo régimen+hora",
     "result": battery.event(start_off="0h", end_off="24h", match=("regime", "hour"), **common)},
    {"name": "us_session", "description": "[13h,21h] sesión US, placebo régimen+hora+weekday",
     "result": battery.event(start_off="13h", end_off="21h", match=("regime", "hour", "weekday"), **common)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
p = variants[0]["result"]
doc = verdict.write_result(
    ID, TITLE, variants=variants, tester="T2",
    data_sources=[
        {"name": "Binance spot BTCUSDT 1h", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/BTCUSDT/1h/",
         "range": f"{px.index[0]:%Y-%m-%d}..{px.index[-1]:%Y-%m-%d}"},
        {"name": "Calendario triple witching (3er viernes mar/jun/sep/dic, derivado)",
         "url": "https://www.cmegroup.com/trading-hours.html", "range": f"{len(ev)} eventos"}],
    notes=(f"Medida = suma de |ret 1h| (movimiento absoluto), no retorno direccional. n={p.get('n_events')} eventos. "
           "Sin SPY/VIX: el test es sobre la ventana de calendario, no sobre el shock de equities; si no hay efecto en "
           "la ventana tampoco lo habría condicionando a la magnitud del witching. Sin P&L (señal de régimen de vol)."))
print(doc["verdict"], doc["verdict_reasons"])
