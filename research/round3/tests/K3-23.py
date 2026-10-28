"""K3-23 — Rebalanceo de fin de trimestre (60/40).

Diseño fijado ANTES de mirar resultados:
- Eventos: cada fin de trimestre calendario (31-mar, 30-jun, 30-sep, 31-dic). t0 = 00:00 UTC del día QE−3
  (ventana de los últimos 3 días). La señal se mide con info hasta t0 (BTC spot 1d y SPY, último cierre ≤ t0).
- Primaria: performance relativa trimestre-a-la-fecha = ret BTC − ret SPY (desde el inicio del trimestre hasta t0).
  Mecanismo contrarian: BTC fuerte vs SPY -> rebalanceadores venden -> retorno 3D negativo (expected −1). Horizonte
  primario 3D (+5D, post-cierre). decision=on_update (1 obs por trimestre). n≈36 -> underpowered (se declara).
- Variantes: (1) rel. perf vs SPY [primaria], (2) ret BTC trimestral solo, (3) rel. perf a fin de MES (n≈108, mismo
  mecanismo con ventana de 3 días).
- P&L: short si señal>0, long si <0, hold 3D.
"""
import _t3 as t
import numpy as np
import pandas as pd
from harness.align import asof
from harness.data import tradfi

ID, TITLE = "K3-23", "Quarter-End Rebalancing Flow"
spy = tradfi.daily("SPY")["close"]
px, fr = t.btc("1d"), t.funding()


def build(freq):
    ends = pd.date_range("2017-03-31", "2026-09-30", freq=freq, tz="UTC")
    t0 = (ends - pd.Timedelta("3D")).as_unit("ns")
    starts = pd.DatetimeIndex([pd.Timestamp(e.year, e.month, 1, tz="UTC") - (pd.DateOffset(months=0 if freq == "ME" else 2))
                               for e in ends]).as_unit("ns")
    b0, b1 = asof(px, starts), asof(px, t0)
    s0, s1 = asof(spy, starts), asof(spy, t0)
    rb = pd.Series(np.log(b1.to_numpy() / b0.to_numpy()), index=t0)
    rs = pd.Series(np.log(s1.to_numpy() / s0.to_numpy()), index=t0)
    return rb.dropna(), (rb - rs).dropna()


rb_q, rel_q = build("QE")
_, rel_m = build("ME")
common = dict(close=px, horizons=["3D", "5D"], primary="3D", expected_sign=-1, decision="on_update", n_perm=5000, funding=fr)
rule = lambda s: np.where(s > 0, -1.0, 1.0)  # noqa: E731
variants = [
    {"name": "rel_perf_vs_spy_QE", "primary": True, "description": "ret BTC − ret SPY QTD a QE−3d; contrarian",
     "result": t.battery.continuous(rel_q, rule=rule, hold="3D", **common)},
    {"name": "btc_qtd_QE", "description": "ret BTC QTD solo", "result": t.battery.continuous(rb_q, **common)},
    {"name": "rel_perf_vs_spy_ME", "description": "mismo a fin de mes (n≈108)", "result": t.battery.continuous(rel_m, **common)},
]
t.finalize(ID, TITLE, variants, [t.src(t.SRC_YAHOO("SPY"), spy), t.src(t.SRC_BINANCE, px), t.src(t.SRC_FUND, fr)],
           notes=f"n trimestres={len(rel_q)} (underpowered). Fin de trimestre calendario (no último día hábil). Ventana QE−3d..QE.")
