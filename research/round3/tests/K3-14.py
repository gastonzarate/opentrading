"""K3-14 — Densidad de eventos macro/expiry (calendario) -> volatilidad realizada futura de BTC.

Diseño fijado ANTES de mirar resultados:
- Predictor EXÓGENO de calendario (conocido semanas antes): para cada día t (00:00 UTC) se cuentan los eventos que caen
  en (t, t+3d]: FOMC (14:00 ET), CPI, NFP (08:30 ET), triple witching US, expiry mensual Deribit/CME (último viernes).
- Objetivo: movimiento absoluto realizado de BTC (suma |r|) en los siguientes 3D (5D secundario).
- Mecanismo: más eventos -> más vol -> expected_sign=+1 sobre la densidad. Controles: movimiento absoluto previo del
  mismo largo + rv (no es var≡vol: el predictor no usa la vol pasada).
- Variantes: (1) densidad ponderada [primaria] FOMC×3, CPI/NFP×2, witching×2, expiry mensual×1; (2) conteo simple;
  (3) 'blackout' (0 eventos en 5D; expected −1).
"""
import _t3 as t
import numpy as np
import pandas as pd

ID, TITLE = "K3-14", "Macro-Blackout Vol Compression (densidad de eventos)"
px, fr = t.btc("1d"), t.funding()
cal = t.calendars_all()
days = px.index  # fin de vela: 00:00 UTC
W = {"fomc": 3, "cpi": 2, "nfp": 2, "witch": 2, "expiry_m": 1}


def density(span_days, weights):
    out = np.zeros(len(days))
    for k, w in weights.items():
        e = cal[k].asi8
        lo = np.searchsorted(e, days.asi8, side="right")
        hi = np.searchsorted(e, (days + pd.Timedelta(days=span_days)).asi8, side="right")
        out += w * (hi - lo)
    return pd.Series(out, index=days)


dw3 = density(3, W)
dc3 = density(3, {k: 1 for k in W})
blk5 = (density(5, {k: 1 for k in W}) == 0).astype(float)
common = dict(close=px, bars_per_h={"3D": 3, "5D": 5}, horizons=["3D", "5D"], primary="3D", n_perm=5000)
variants = [
    {"name": "weighted_3d", "primary": True, "description": "densidad ponderada de eventos en (t,t+3d]",
     "result": t.vol_continuous(dw3, expected_sign=1, **common)},
    {"name": "count_3d", "description": "conteo simple", "result": t.vol_continuous(dc3, expected_sign=1, **common)},
    {"name": "blackout_5d", "description": "1 si 0 eventos en 5D (vol baja)", "result": t.vol_continuous(blk5, expected_sign=-1, **common)},
]
t.finalize(ID, TITLE, variants, [{"name": "FOMC/BLS (via ALFRED)/Deribit-CME expiry calendars", "url": "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm", "range": "2017..2026"},
           {"name": "ALFRED vintage dates (NFP/CPI release days)", "url": "https://alfred.stlouisfed.org/series/downloaddata?seid=PAYEMS", "range": "2017..2026"},
           t.src(t.SRC_BINANCE, px)], vol_type=True,
           notes="Fechas BLS desde ALFRED (bls.gov da 403). Objetivo = movimiento absoluto; sin P&L direccional.")
