"""K2-18 — Timestamp de presentaciones en EDGAR de emisores cripto-relevantes y reacción de BTC en la hora siguiente.

Datos: SEC EDGAR submissions (data.sec.gov) vía harness/data/edgar.py, con User-Agent de la variable SEC_USER_AGENT (no está en el
repo) a ≤5 req/s. `acceptanceDateTime` = instante de publicación en EDGAR = available_at.

Alcance (declarado): la ficha pide medir la LATENCIA entre el feed estructurado y la difusión mediática. No hay timestamps de
difusión en medios, así que se testea la mitad medible: si BTC reacciona en [t, t+60 min] al instante exacto de la presentación.
Los dockets judiciales (CourtListener/PACER: 401 sin token) y los 19b-4 (Cboe, no EDGAR) quedan fuera.

Diseño fijado ANTES de mirar resultados:
- Universo (CIK verificados por nombre): ETF/trusts de BTC: Grayscale Bitcoin Trust, iShares Bitcoin Trust, Fidelity Wise Origin, ARK 21Shares,
  Bitwise Bitcoin ETF, VanEck Bitcoin ETF, CoinShares Bitcoin ETF -> formularios S-1, S-1/A, 8-K, 8-A12B. Corporativos: Coinbase, Strategy (MSTR),
  MARA, Riot -> 8-K con ítems 1.01, 7.01 u 8.01 (anuncios; excluye resultados 2.02 y votaciones 5.07).
- Variable: movimiento absoluto de BTC (suma de |r| de velas 15m; reloj sintético) en [t, t+60 min], expected_sign = +1 (la ficha
  no da dirección y la 'materialidad' no es clasificable de forma mecánica). Placebo: ventanas aleatorias de 60 min, mismo régimen
  (200dMA) y misma hora UTC, que no tocan eventos (5000 réplicas). Eventos duplicados en la misma vela: los deduplica el harness.
- Variantes (9; las dos 'hours' piden descartar presentaciones fuera de 06:00-17:30 ET por pedido de la auditoría de R; las dos 'weekday' añadidas tras ver que el placebo sin día de la semana mezcla fines de semana, que EDGAR no tiene): [0,60m] todos [primaria]; [0,15m]; [0,4h]; solo ETF [0,60m].
- Sin P&L direccional: techo 🟡. N grande pero con filings rutinarios (poca materialidad).
"""
import _t3 as t
import numpy as np
import pandas as pd
from harness.data import edgar

SUPPORT = "T3 (apoyo a T5)"
ID, TITLE = "K2-18", "Regulatory-Filing Timestamp Edge (EDGAR)"
ETF = {1588489: "GBTC", 1980994: "IBIT", 1852317: "FBTC", 1869699: "ARKB", 1763415: "BITB", 1838028: "HODL", 1841175: "BRRR"}
CORP = {1679788: "COIN", 1050446: "MSTR", 1507605: "MARA", 1167419: "RIOT"}
rows = []
for cik, tk in ETF.items():
    d = edgar.filings(cik)
    d = d[d["form"].isin(["S-1", "S-1/A", "8-K", "8-A12B"])]
    rows += [{"avail": a, "grp": "ETF", "tk": tk, "form": f} for a, f in zip(d["accepted"], d["form"])]
for cik, tk in CORP.items():
    d = edgar.filings(cik)
    d = d[(d["form"] == "8-K") & d["items"].astype(str).str.contains(r"1\.01|7\.01|8\.01")]
    rows += [{"avail": a, "grp": "CORP", "tk": tk, "form": "8-K"} for a in d["accepted"]]
ev = pd.DataFrame(rows)
c15 = t.btc("15m")
clock = t.absmove_clock(c15)
ev = ev[(ev["avail"] > c15.index[0] + pd.Timedelta("40D")) & (ev["avail"] < c15.index[-1] - pd.Timedelta("5h"))]
kw = dict(close=clock, expected_sign=1, n_placebo=5000, trade=False)
E_all, E_etf = pd.DatetimeIndex(ev["avail"]), pd.DatetimeIndex(ev.loc[ev["grp"] == "ETF", "avail"])
_et = ev["avail"].dt.tz_convert("America/New_York")
_hrs = _et.dt.hour + _et.dt.minute / 60
in_hours = (_et.dt.dayofweek < 5) & (_hrs >= 6.0) & (_hrs <= 17.5)  # horario en que la difusión es contemporánea (auditoría de R)
E_hours = pd.DatetimeIndex(ev.loc[in_hours, "avail"])
variants = [
    {"name": "all_0_60m", "primary": True, "description": "|r| BTC [t,+60m], todos", "result": t.battery.event(start_off="0min", end_off="60min", events=E_all, **kw)},
    {"name": "all_0_15m", "description": "[t,+15m]", "result": t.battery.event(start_off="0min", end_off="15min", events=E_all, **kw)},
    {"name": "all_0_4h", "description": "[t,+4h]", "result": t.battery.event(start_off="0min", end_off="240min", events=E_all, **kw)},
    {"name": "all_0_60m_weekday", "description": "[t,+60m], placebo además emparejado por día de la semana (EDGAR publica solo en días hábiles)", "result": t.battery.event(start_off="0min", end_off="60min", events=E_all, match=("regime", "hour", "weekday"), **kw)},
    {"name": "all_0_4h_weekday", "description": "[t,+4h] con placebo emparejado por día de la semana", "result": t.battery.event(start_off="0min", end_off="240min", events=E_all, match=("regime", "hour", "weekday"), **kw)},
    {"name": "hours_0_60m", "description": "solo aceptaciones 06:00-17:30 ET en días hábiles [t,+60m] (difusión contemporánea; pedido de R)", "result": t.battery.event(start_off="0min", end_off="60min", events=E_hours, **kw)},
    {"name": "hours_0_60m_weekday", "description": "06:00-17:30 ET [t,+60m] con placebo emparejado por día de la semana (pedido del TL)", "result": t.battery.event(start_off="0min", end_off="60min", events=E_hours, match=("regime", "hour", "weekday"), **kw)},
    {"name": "hours_0_15m", "description": "idem [t,+15m]", "result": t.battery.event(start_off="0min", end_off="15min", events=E_hours, **kw)},
    {"name": "etf_0_60m", "description": "solo ETF/trusts [t,+60m]", "result": t.battery.event(start_off="0min", end_off="60min", events=E_etf, **kw)},
]
t.finalize(ID, TITLE, variants, [
    {"name": "SEC EDGAR submissions API (acceptanceDateTime)", "url": "https://data.sec.gov/submissions/", "range": f"{ev['avail'].min():%Y-%m-%d}..{ev['avail'].max():%Y-%m-%d} ({len(ev)} presentaciones)"},
    t.src({"name": "Binance spot BTCUSDT 15m", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/BTCUSDT/15m/"}, c15),
    {"name": "CourtListener (dockets) — intentado", "url": "https://www.courtlistener.com/api/rest/v4/search/", "range": "401 requiere token"}],
    notes=(f"En horario 06:00-17:30 ET de días hábiles: {int(in_hours.sum())} de {len(ev)} ({len(ev)-int(in_hours.sum())} fuera). {len(ev)} presentaciones ({int((ev.grp=='ETF').sum())} ETF/trusts, {int((ev.grp=='CORP').sum())} corporativas). Sin latencia vs medios (no hay timestamps de difusión): se mide la reacción al instante de EDGAR. "
           "Materialidad no clasificada (filings rutinarios diluyen). Dockets y 19b-4 fuera de alcance. Resolución 15m: [0,15m] incluye la vela en curso del evento. La variante [0,4h] sin día de la semana da p=0.0002 pero es artefacto del placebo (mezcla fines de semana, que EDGAR no tiene); con emparejamiento por día de la semana los estratos quedan vacíos (placebo sin candidatos, p degenerado) y la de 60 min da p=0.33."),
    tester=SUPPORT)
