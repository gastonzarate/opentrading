"""K3-20 — Cambio de régimen de correlación Nasdaq-100/BTC.

Diseño fijado ANTES de mirar resultados:
- Rejilla temporal = cierres de sesión NDX (16:00 ET en UTC, Yahoo ^NDX). BTC se muestrea a esos mismos instantes
  (cierre de la vela 1h de Binance que termina a las 16:00 ET) para que ambos retornos sean sincrónicos.
  Señal conocida en el cierre NDX; decisión por barra diaria (00:00 UTC siguiente) -> sin look-ahead.
- corr20 = correlación rolling de 20 sesiones de retornos log BTC y NDX; d_corr = corr20_t − corr20_{t−10}.
- Primaria: desacople direccional = (ret20 BTC − ret20 NDX) si d_corr<0 (la correlación cae), 0 si no.
  Mecanismo: BTC se desacopla al alza (> NDX) -> continuación (+1); desacople a la baja -> más caída. Horizonte 5D
  (3D y 10D de la ficha).
- Variantes: (1) desacople direccional [primaria], (2) d_corr plano (esperado +1: la caída de corr marca fragilidad),
  (3) nivel corr20. Control: retorno 20d de NDX (evita que sea beta) además de vol.
"""
import _t3 as t
import numpy as np
import pandas as pd
from harness.align import asof
from harness.data import tradfi

ID, TITLE = "K3-20", "Nasdaq/BTC Correlation Regime Shift"
ndx = tradfi.daily("^NDX")["close"]
p1h, px, fr = t.btc("1h"), t.btc("1d"), t.funding()
b = asof(p1h, ndx.index)
b.index = ndx.index
ok = b.notna()
rn, rb = np.log(ndx[ok]).diff(), np.log(b[ok]).diff()
corr = rb.rolling(20).corr(rn)
dcorr = corr - corr.shift(10)
rel20 = np.log(b[ok]).diff(20) - np.log(ndx[ok]).diff(20)
direc = rel20.where(dcorr < 0, 0.0).where(corr.notna())
ndx20 = np.log(ndx).diff(20)
common = dict(close=px, horizons=["3D", "5D", "10D"], primary="5D", expected_sign=1, controls={"ndx_ret20": ndx20}, n_perm=5000, funding=fr)
rule = lambda s: np.where(s > 0.05, 1.0, np.where(s < -0.05, -1.0, 0.0))  # noqa: E731
variants = [
    {"name": "decoupling_dir", "primary": True, "description": "(ret20 BTC−NDX) cuando d_corr<0; +1 continuación",
     "result": t.battery.continuous(direc, rule=rule, hold="5D", **common)},
    {"name": "d_corr", "description": "cambio de corr20 en 10 sesiones", "result": t.battery.continuous(dcorr, **common)},
    {"name": "corr_level", "description": "nivel corr20", "result": t.battery.continuous(corr, **common)},
]
t.finalize(ID, TITLE, variants, [t.src(t.SRC_YAHOO("^NDX"), ndx), t.src(t.SRC_BINANCE, px), t.src(t.SRC_FUND, fr)],
           notes="BTC muestreado al cierre NDX; rolling 20 sesiones (autocorrelado) -> manda el IC no solapado. Control NDX ret20 en partial_all_controls.")
