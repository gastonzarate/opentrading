"""K3-12 — FOMC Pre-Announcement Drift en BTC (long en [anuncio-24h, anuncio]).

Ficha: docs/research/round3/k3-calendario-crossasset.md §K3-12 (Lucca & Moench 2015).
Diseño fijado ANTES de mirar resultados:
- Eventos: reuniones FOMC PROGRAMADAS (fecha publicada ~1 año antes => entrar antes del
  anuncio no tiene look-ahead). Excluye no programadas, notation votes y la cancelada.
  Ancla = statement 14:00 ET (18:00/19:00 UTC según DST).
- Primaria: CAR log BTCUSDT spot 1h en [-24h, 0h], expected_sign=+1, placebo de 5000
  réplicas con ventanas de 24 h emparejadas por régimen (200dMA) y hora UTC del ancla,
  que no tocan ninguna ventana FOMC.
- Variantes: [-48h,0h], [-12h,0h] y la primaria con placebo emparejado también por día de
  la semana (los FOMC caen miércoles).
- P&L: long durante la ventana, 0.08 % RT + funding BTCUSDT perp (desde 2019-09).
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import pandas as pd  # noqa: E402

from harness import battery, verdict  # noqa: E402
from harness.data import binance, calendars  # noqa: E402

ID, TITLE = "K3-12", "FOMC Pre-Announcement Drift (BTC)"

px = binance.klines("BTCUSDT", "1h", "spot")["close"]
fr = binance.funding_rate("BTCUSDT", "um")
fomc = calendars.fomc_meetings(2017)
sched = fomc[(fomc["kind"] == "scheduled") & fomc["announce_at"].notna()]
events = pd.DatetimeIndex(sched["announce_at"])
# Muestra fija (auditada): reuniones hasta EVENTS_END. La FOMC del 2026-10-28 queda fuera por decisión
# del TL, para que la muestra no cambie al re-correr.
EVENTS_END = pd.Timestamp("2026-10-27", tz="UTC")
events = events[(events - pd.Timedelta("48h") >= px.index[0]) & (events <= px.index[-1]) & (events <= EVENTS_END)]

common = dict(close=px, events=events, expected_sign=1, n_placebo=5000, funding=fr)
variants = [
    {"name": "pre24h", "primary": True, "description": "[-24h,0h], placebo régimen+hora",
     "result": battery.event(start_off="-24h", end_off="0h", **common)},
    {"name": "pre48h", "description": "[-48h,0h], placebo régimen+hora",
     "result": battery.event(start_off="-48h", end_off="0h", **common)},
    {"name": "pre12h", "description": "[-12h,0h], placebo régimen+hora",
     "result": battery.event(start_off="-12h", end_off="0h", **common)},
    {"name": "pre24h_weekday", "description": "[-24h,0h], placebo régimen+hora+día de semana",
     "result": battery.event(start_off="-24h", end_off="0h", match=("regime", "hour", "weekday"), **common)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
prim = variants[0]["result"]
doc = verdict.write_result(
    ID, TITLE, variants=variants, tester="H",
    data_sources=[
        {"name": "Calendario FOMC (Fed)", "url": calendars.CURRENT,
         "range": f"{events[0]:%Y-%m-%d}..{events[-1]:%Y-%m-%d} ({len(events)} reuniones programadas)"},
        {"name": "Calendario FOMC histórico (Fed)", "url": "https://www.federalreserve.gov/monetarypolicy/fomchistorical2020.htm",
         "range": "2017-2020"},
        {"name": "Binance spot BTCUSDT 1h", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/BTCUSDT/1h/",
         "range": f"{px.index[0]:%Y-%m-%d}..{px.index[-1]:%Y-%m-%d}"},
        {"name": "Binance USDT-M fundingRate BTCUSDT",
         "url": "https://data.binance.vision/?prefix=data/futures/um/monthly/fundingRate/BTCUSDT/",
         "range": f"{fr.index[0]:%Y-%m-%d}..{fr.index[-1]:%Y-%m-%d}"}],
    notes=("Event-study con 1 obs por reunión (no solapado por construcción). Statement 14:00 ET. "
           f"Primaria: CAR {prim['mean']:+.4f} vs placebo {prim['placebo_mean']:+.4f} (p bilateral "
           f"{prim['p_placebo']:.3f}, unilateral {prim['p_one_sided']:.3f}); IS {prim['oos']['is']['mean']:+.4f} "
           f"-> OOS (desde {prim['oos']['oos']['from'][:10]}) {prim['oos']['oos']['mean']:+.4f}. La CAR normalizada "
           f"por vol da p={prim['vol_normalized']['p_placebo']:.3f}, pero no compensa el null crudo ni el OOS nulo. "
           f"Media por año: { {k: round(v, 4) for k, v in prim['by_year'].items()} } (concentrado en 2020 y 2022). "
           "P&L long solo en la ventana; funding perp desde 2019-09, antes solo costo de 0.08 % RT."))
print(doc["verdict"], doc["verdict_reasons"])
