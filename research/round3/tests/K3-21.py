"""K3-21 — Premium de MSTR vs su BTC (PROXY: sin historial de holdings).

Limitación declarada: el premium a NAV exige holdings históricos de BTC (8-K en SEC EDGAR). data.sec.gov y
www.sec.gov devuelven 403 a clientes sin User-Agent con contacto real; strategy.com/api/bitcoin/history 403; bitbo/
coingecko solo dan el valor actual. Se usa un PROXY: relación de precios MSTR/BTC sin holdings, normalizada contra su
media móvil (absorbe la deriva por acumulación de BTC por acción). Es una medida más ruidosa del premium; el veredicto
aplica al proxy.

Diseño fijado ANTES de mirar resultados:
- rel = ln(MSTR cierre) − ln(BTC al cierre NDX 16:00 ET) ; z = (rel − media rolling 180 sesiones) / sd rolling 180.
- Señal conocida al cierre de la sesión; decisión en la barra diaria siguiente. Contrarian: premium alto -> BTC baja
  (expected −1). Horizontes 3D, 5D, 10D; primario 5D.
- Variantes: (1) z180 [primaria], (2) z90, (3) z180 de la parte de MSTR no explicada por BTC
  (residuo de regresión rolling ret MSTR ~ ret BTC, acumulado 20 sesiones).
- Control: ret 10d de MSTR (aislar el premium del propio retorno de MSTR) + vol.
"""
import _t3 as t
import numpy as np
import pandas as pd
from harness.align import asof
from harness.data import tradfi

ID, TITLE = "K3-21", "MSTR/Equity-Proxy Premium Divergence (proxy sin holdings)"
m = tradfi.daily("MSTR")["close"]
p1h, px, fr = t.btc("1h"), t.btc("1d"), t.funding()
b = asof(p1h, m.index); b.index = m.index
ok = b.notna()
m, b = m[ok], b[ok]
rel = np.log(m) - np.log(b)
z = lambda s, n: (s - s.rolling(n).mean()) / s.rolling(n).std()  # noqa: E731
z180, z90 = z(rel, 180), z(rel, 90)
rm, rb = np.log(m).diff(), np.log(b).diff()
beta = rm.rolling(120).cov(rb) / rb.rolling(120).var()
resid20 = (rm - beta.shift(1) * rb).rolling(20).sum()
zres = z(resid20.cumsum(), 180)
m10 = np.log(m).diff(10)
common = dict(close=px, horizons=["3D", "5D", "10D"], primary="5D", expected_sign=-1, controls={"mstr_ret10": m10}, n_perm=5000, funding=fr)
rule = lambda s: np.where(s > 1, -1.0, np.where(s < -1, 1.0, 0.0))  # noqa: E731
variants = [
    {"name": "z180", "primary": True, "description": "z 180 sesiones de ln(MSTR/BTC); contrarian",
     "result": t.battery.continuous(z180, rule=rule, hold="5D", **common)},
    {"name": "z90", "description": "z 90 sesiones", "result": t.battery.continuous(z90, **common)},
    {"name": "z180_resid", "description": "z180 del residuo MSTR no explicado por BTC", "result": t.battery.continuous(zres, **common)},
]
t.finalize(ID, TITLE, variants, [t.src(t.SRC_YAHOO("MSTR"), m), t.src(t.SRC_BINANCE, px), t.src(t.SRC_FUND, fr),
           {"name": "SEC EDGAR 8-K MSTR (holdings) — intentado", "url": "https://data.sec.gov/api/xbrl/companyfacts/CIK0001050446.json", "range": "403 sin UA con contacto"}],
           notes="PROXY sin holdings (ver docstring). Premium real a NAV no testeado.")
