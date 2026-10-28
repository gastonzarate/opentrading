"""K3-02 — Quarterly-Expiry Gamma Flip (régimen de vol tras el vencimiento trimestral de Deribit).

Ficha: docs/research/round3/k3-calendario-crossasset.md §K3-02.
Diseño fijado ANTES de mirar resultados:
- Eventos: último viernes de mar/jun/sep/dic 08:00 UTC (expiry trimestral Deribit), 2019-2026.
- Medida: suma de |ret 1h| de BTC (abs_proxy). Hipótesis: T+0..T+5 más volátil que ventanas control.
- Primaria: [0h,+120h], expected_sign=+1, placebo 5000 emparejado por régimen+hora+weekday.
- Variantes: [0h,72h]; sin weekday; PRE [-120h,0] con expected_sign=-1 (supresión previa).
- Sin P&L: veredicto máximo DÉBIL-REAL (feature de régimen). El gamma de dealers no se observa
  (OI por strike histórico no existe gratis); se testea solo el calendario como proxy.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import pandas as pd  # noqa: E402
from _t2util import abs_proxy, deribit_expiries  # noqa: E402

from harness import battery, verdict  # noqa: E402
from harness.data import binance  # noqa: E402

ID, TITLE = "K3-02", "Quarterly-Expiry Gamma Flip (vol post-trimestral)"
px = binance.klines("BTCUSDT", "1h", "spot")["close"]
ev = deribit_expiries(2019, 2026, quarterly_only=True)
ev = ev[(ev >= px.index[0] + pd.Timedelta("200h")) & (ev <= px.index[-1] - pd.Timedelta("130h")) & (ev >= pd.Timestamp("2019-03-01", tz="UTC"))]
ap = abs_proxy(px)
daily = px.resample("1D").last().dropna()
m3 = ("regime", "hour", "weekday")
common = dict(close=ap, events=ev, n_placebo=5000, trade=False, regime_close=daily)
variants = [
    {"name": "post120_wd", "primary": True, "description": "[0,120h] expected +1, placebo régimen+hora+weekday",
     "result": battery.event(start_off="0h", end_off="120h", expected_sign=1, match=m3, **common)},
    {"name": "post72_wd", "description": "[0,72h] expected +1",
     "result": battery.event(start_off="0h", end_off="72h", expected_sign=1, match=m3, **common)},
    {"name": "post120", "description": "[0,120h] expected +1, sin weekday",
     "result": battery.event(start_off="0h", end_off="120h", expected_sign=1, match=("regime", "hour"), **common)},
    {"name": "pre120_wd", "description": "PRE [-120h,0] expected -1 (supresión previa)",
     "result": battery.event(start_off="-120h", end_off="0h", expected_sign=-1, match=m3, **common)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
p = variants[0]["result"]
doc = verdict.write_result(
    ID, TITLE, variants=variants, tester="T2",
    data_sources=[
        {"name": "Binance spot BTCUSDT 1h", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/BTCUSDT/1h/",
         "range": f"{px.index[0]:%Y-%m-%d}..{px.index[-1]:%Y-%m-%d}"},
        {"name": "Calendario expiries Deribit (último viernes 08:00 UTC, derivado)", "url": "https://www.deribit.com/kb/deribit-options-expiry-specs",
         "range": f"{len(ev)} expiries trimestrales"}],
    notes=(f"n={p.get('n_events')} eventos. Test de calendario sobre movimiento absoluto; el gamma agregado (OI por strike) "
           "no es observable históricamente (ver K3-01/K3-06 DATA-GATED). Sin P&L: señal de régimen de vol."))
print(doc["verdict"], doc["verdict_reasons"])
