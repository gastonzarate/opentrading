"""K3-25 — Triple witching de equities US -> vol de BTC.

Diseño fijado ANTES de mirar resultados:
- Eventos: tercer viernes de mar/jun/sep/dic (jueves si es Good Friday). Calendario público conocido de antemano.
- Variable: movimiento absoluto realizado de BTC (suma de |r| 1h) en la ventana [00:00 UTC del viernes, +24h]
  (cubre el cierre US 20:00/21:00 UTC). Reloj sintético exp(cumsum|r|) -> CAR de event_study = movimiento absoluto.
- Placebo emparejado por régimen, hora (00:00 UTC) y día de la semana (viernes) en ventanas sin eventos. expected_sign=+1.
- Separación de K3-02 (expiry cripto): el expiry trimestral Deribit cae el ÚLTIMO viernes (≥ 7 días después del
  witching), por lo que las ventanas no coinciden; se verifica con un filtro de ±3 días.
- Variantes: [0h,24h] primaria; [0h,48h]; [-24h,24h]; ventana US cash 13:30-21:00 UTC no-DST aprox. (14:00-21:00).
"""
import _t3 as t
import numpy as np
import pandas as pd

ID, TITLE = "K3-25", "Triple-Witching Spillover (equities US -> vol BTC)"
c = t.btc("1h")
clock = t.absmove_clock(c)
cal = t.calendars_all()
ev = cal["witch"].normalize().tz_convert("UTC") if False else pd.DatetimeIndex([x.normalize() for x in cal["witch"]]).as_unit("ns")
ev = ev[(ev >= clock.index[0] + pd.Timedelta("8D")) & (ev + pd.Timedelta("48h") <= clock.index[-1])]
exp_q = cal["expiry_q"]
coincide = [(abs((e - exp_q).total_seconds()) < 3 * 86400).any() for e in ev]
common = dict(close=clock, events=ev, expected_sign=1, n_placebo=5000, trade=False)
m3 = ("regime", "hour", "weekday")
variants = [
    {"name": "abs_0_24h", "primary": True, "description": "|r| acumulado [0,24h], placebo régimen+hora+viernes",
     "result": t.battery.event(start_off="0h", end_off="24h", match=m3, **common)},
    {"name": "abs_0_48h", "description": "[0,48h]", "result": t.battery.event(start_off="0h", end_off="48h", match=m3, **common)},
    {"name": "abs_m24_24h", "description": "[-24h,24h]", "result": t.battery.event(start_off="-24h", end_off="24h", match=m3, **common)},
    {"name": "abs_14_21h", "description": "ventana US 14:00-21:00 UTC", "result": t.battery.event(start_off="14h", end_off="21h", match=m3, **common)},
]
t.finalize(ID, TITLE, variants, [t.src({"name": "Calendario triple witching (3er viernes trimestral)", "url": "https://www.cmegroup.com/trading/equity-index/"}, clock),
           t.src(t.SRC_BINANCE, c)], vol_type=True,
           notes=f"{len(ev)} eventos; coincidencias con expiry cripto trimestral (±3d): {int(sum(coincide))}. Sin P&L (variable de vol).")
