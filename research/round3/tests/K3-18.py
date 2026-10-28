"""K3-18 — Participación del volumen de ETFs spot (IBIT+FBTC) sobre el spot cripto.

Diseño fijado ANTES de mirar resultados:
- share_t = ln( volumen en $ de IBIT+FBTC en la sesión t / volumen en $ de Binance spot BTCUSDT entre el cierre de la
  sesión t−1 y el de la sesión t (16:00 ET)). Conocido al cierre de la sesión t (16:00 ET); decisión en la barra diaria
  siguiente. Volumen ETF en $ = volumen × cierre (aprox.).
- Señal: z-score de 60 sesiones de share. Alza de la participación ETF = flujo allocator pegajoso -> continuación
  (expected_sign = +1). Horizontes 3D, 5D, 10D; primario 5D.
- Variantes: (1) z60 [primaria]; (2) share en nivel; (3) cambio de share a 10 sesiones.
- Control: retorno BTC 5 sesiones previo (evita que sea precio) además de vol. Historia desde 2024-01-11.
"""
import _t3 as t
import numpy as np
import pandas as pd
from harness.align import asof
from harness.data import binance, tradfi

ID, TITLE = "K3-18", "ETF Volume-Share Rotation"
ibit, fbtc = tradfi.daily("IBIT"), tradfi.daily("FBTC")
k1h = binance.klines("BTCUSDT", "1h", "spot")
p1h, px, fr = k1h["close"], t.btc("1d"), t.funding()
qv = k1h["quote_volume"].cumsum()
etf_usd = (ibit["volume"] * ibit["close"]).add(fbtc["volume"] * fbtc["close"], fill_value=0.0)
q1 = asof(qv, etf_usd.index).to_numpy()
q0 = np.r_[np.nan, q1[:-1]]
btc_usd = pd.Series(q1 - q0, index=etf_usd.index)
share = np.log(etf_usd / btc_usd).replace([np.inf, -np.inf], np.nan).dropna()
z60 = ((share - share.rolling(60).mean()) / share.rolling(60).std()).dropna()
r5 = np.log(px).diff(5)
kw = dict(close=px, horizons=["3D", "5D", "10D"], primary="5D", expected_sign=1, controls={"btc_ret5": r5}, n_perm=5000, funding=fr)
rule = lambda s: np.where(s > 1, 1.0, np.where(s < -1, -1.0, 0.0))  # noqa: E731
variants = [
    {"name": "z60_share", "primary": True, "description": "z60 de ln(vol ETF/vol Binance)", "result": t.battery.continuous(z60, rule=rule, hold="5D", **kw)},
    {"name": "share_level", "description": "share en nivel", "result": t.battery.continuous(share, **kw)},
    {"name": "d10_share", "description": "cambio 10 sesiones", "result": t.battery.continuous(share.diff(10).dropna(), **kw)},
]
t.finalize(ID, TITLE, variants, [t.src(t.SRC_YAHOO("IBIT"), ibit), t.src(t.SRC_YAHOO("FBTC"), fbtc), t.src(t.SRC_BINANCE, px), t.src(t.SRC_FUND, fr)],
           notes="Volumen ETF de Yahoo en $ aprox (vol×cierre). Denominador: volumen $ de Binance spot entre cierres consecutivos de NY. n≈680 sesiones; power limitado.")
