"""K3-05 — Options Expiry Vol-Crush Carry (IV inflada antes del expiry, colapso después).

Ficha: docs/research/round3/k3-calendario-crossasset.md §K3-05.
Diseño fijado ANTES de mirar resultados:
- Eventos: último viernes de cada mes 08:00 UTC (expiry mensual Deribit). Abs-proxy desde 2019-03;
  DVOL (IV 30d, Deribit) desde 2021-03.
- Primaria (proxy de la ficha): suma de |ret 1h| BTC en POST [0h,+48h] menor que en ventanas comparables
  (expected_sign=-1), placebo 5000 régimen+hora+weekday.
- Variantes: DVOL log-cambio [0h,+24h] (crush, -1); DVOL [-48h,0h] (inflado previo, +1);
  abs-proxy PRE [-48h,0h] (+1).
- Caveat: DVOL es 30d constante interpolada entre los dos expiries próximos; el roll del expiry mueve
  mecánicamente el índice. No hay IV por strike ni IV de la serie corta (no existe histórico gratis).
- Sin P&L: veredicto máximo DÉBIL-REAL.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import pandas as pd  # noqa: E402
from _t2util import abs_proxy, deribit_expiries  # noqa: E402

from harness import battery, verdict  # noqa: E402
from harness.data import binance, deribit  # noqa: E402

ID, TITLE = "K3-05", "Options Expiry Vol-Crush Carry"
px = binance.klines("BTCUSDT", "1h", "spot")["close"]
dv = deribit.dvol("BTC", 3600)["close"]
ev_all = deribit_expiries(2019, 2026)
ev = ev_all[(ev_all >= pd.Timestamp("2019-03-01", tz="UTC")) & (ev_all <= px.index[-1] - pd.Timedelta("60h"))]
ev_dv = ev[ev >= dv.index[0] + pd.Timedelta("100h")]
ap = abs_proxy(px)
daily = px.resample("1D").last().dropna()
m3 = ("regime", "hour", "weekday")
common = dict(n_placebo=5000, trade=False, regime_close=daily, match=m3)
variants = [
    {"name": "abs_post48", "primary": True, "description": "|ret| post [0,48h] < control, expected -1",
     "result": battery.event(ap, ev, "0h", "48h", expected_sign=-1, **common)},
    {"name": "dvol_post24", "description": "DVOL log-cambio [0,24h], expected -1",
     "result": battery.event(dv, ev_dv, "0h", "24h", expected_sign=-1, **common)},
    {"name": "dvol_pre48", "description": "DVOL log-cambio [-48h,0], expected +1",
     "result": battery.event(dv, ev_dv, "-48h", "0h", expected_sign=1, **common)},
    {"name": "abs_pre48", "description": "|ret| pre [-48h,0], expected +1",
     "result": battery.event(ap, ev, "-48h", "0h", expected_sign=1, **common)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
p = variants[0]["result"]
doc = verdict.write_result(
    ID, TITLE, variants=variants, tester="T2",
    data_sources=[
        {"name": "Binance spot BTCUSDT 1h", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/BTCUSDT/1h/",
         "range": f"{px.index[0]:%Y-%m-%d}..{px.index[-1]:%Y-%m-%d}"},
        {"name": "Deribit DVOL BTC 1h", "url": "https://www.deribit.com/api/v2/public/get_volatility_index_data",
         "range": f"{dv.index[0]:%Y-%m-%d}..{dv.index[-1]:%Y-%m-%d}"},
        {"name": "Calendario expiries mensuales Deribit (derivado)", "url": "https://www.deribit.com/kb/deribit-options-expiry-specs",
         "range": f"{len(ev)} expiries (abs), {len(ev_dv)} (DVOL)"}],
    notes=(f"n={p.get('n_events')} expiries mensuales (primaria). DVOL es IV 30d constante: el roll del expiry puede mover el índice "
           "mecánicamente; sin IV de la serie corta no se mide el VRP puro de la ficha. Sin P&L. "
           f"VARIANTE SECUNDARIA (no primaria, Bonferroni n=4): DVOL cae {variants[1]['result']['mean']:+.4f} en 24h tras el expiry vs placebo "
           f"{variants[1]['result']['placebo_mean']:+.4f} (p={variants[1]['result']['p_placebo']:.4f}, OOS mismo signo); es consistente con vol-crush "
           "pero puede ser artefacto mecánico del roll del DVOL (30d interpolado) y NO se traduce en menor movimiento realizado "
           "(variante primaria null). Útil como feature de IV, no como señal de precio."))
print(doc["verdict"], doc["verdict_reasons"])
