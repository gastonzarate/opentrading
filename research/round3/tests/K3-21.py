"""K3-21 — Premium de MSTR vs su NAV en BTC (v2: con holdings reales).

v1 fue un proxy sin holdings (SEC EDGAR da 403 sin UA con contacto). v2 usa la tabla pública de compras de Strategy
(strategy.com/purchases vía Wayback; harness/data/mstr.py): 124 anuncios 2020-08→2026-10 con holdings acumulados.
Acciones en circulación solo desde 2025-06-30, de modo que:

Diseño fijado ANTES de mirar resultados v2:
- Primaria: premium ajustado por holdings = ln(MSTR) − ln(holdings_t · BTC_t) (holdings del último anuncio, conocido desde
  las 00:00 UTC del día siguiente; BTC al cierre NDX 16:00 ET), normalizado con z de 180 sesiones. La media móvil absorbe
  la dilución lenta de acciones (precio ajustado por el split 10:1 de 2024). Contrarian: premium alto -> BTC baja
  (expected_sign −1). Horizontes 3D, 5D, 10D; primario 5D.
- Variantes: (2) mNAV de patrimonio verdadero = MSTR · acciones básicas / (holdings · BTC), z60, solo desde 2025-06;
  (3) proxy v1 sin holdings (z180 de ln(MSTR/BTC)).
- Control: retorno 10d de MSTR + vol (aísla el premium del propio retorno de MSTR). Reflexividad (MSTR compra BTC con
  emisión cuando el premium es alto) documentada; la compra es posterior al anuncio y entra por holdings.
"""
import _t3 as t
import numpy as np
import pandas as pd
from harness.align import asof
from harness.data import mstr, tradfi

ID, TITLE = "K3-21", "MSTR/Equity-Proxy Premium Divergence (holdings reales)"
m = tradfi.daily("MSTR")["close"]
p1h, px, fr = t.btc("1h"), t.btc("1d"), t.funding()
h = mstr.holdings()
b = asof(p1h, m.index); b.index = m.index
ok = b.notna()
m, b = m[ok], b[ok]
hold = asof(h["btc_holdings"], m.index); hold.index = m.index
sh = asof(h["basic_shares_outstanding"].dropna(), m.index); sh.index = m.index
prem = (np.log(m) - np.log(hold * b)).where(hold.notna())
z = lambda s, n: (s - s.rolling(n).mean()) / s.rolling(n).std()  # noqa: E731
z180 = z(prem, 180)
mnav = (m * sh / (hold * b))
zmn = z(np.log(mnav), 60)
rel = np.log(m) - np.log(b)
z_v1 = z(rel, 180)
m10 = np.log(m).diff(10)
kw = dict(close=px, horizons=["3D", "5D", "10D"], primary="5D", expected_sign=-1, controls={"mstr_ret10": m10}, n_perm=5000, funding=fr)
rule = lambda s: np.where(s > 1, -1.0, np.where(s < -1, 1.0, 0.0))  # noqa: E731
variants = [
    {"name": "z180_holdings_adj", "primary": True, "description": "z180 de ln(MSTR/(holdings·BTC)); contrarian",
     "result": t.battery.continuous(z180.dropna(), rule=rule, hold="5D", **kw)},
    {"name": "mnav_equity_z60", "description": "z60 de ln(mNAV patrimonio) desde 2025-06", "result": t.battery.continuous(zmn.dropna(), **kw)},
    {"name": "v1_proxy_no_holdings", "description": "z180 de ln(MSTR/BTC) (v1)", "result": t.battery.continuous(z_v1.dropna(), **kw)},
]
t.finalize(ID, TITLE, variants, [t.src(t.SRC_YAHOO("MSTR"), m), t.src(t.SRC_BINANCE, px), t.src(t.SRC_FUND, fr),
           {"name": "Strategy purchases (holdings, 124 anuncios) vía Wayback", "url": "https://www.strategy.com/purchases", "range": f"{h['date_of_purchase'].min():%Y-%m-%d}..{h['date_of_purchase'].max():%Y-%m-%d}"},
           {"name": "SEC EDGAR 8-K — intentado", "url": "https://data.sec.gov/api/xbrl/companyfacts/CIK0001050446.json", "range": "403 sin UA con contacto (no usado)"}],
           notes=("v2 con holdings reales (tabla de compras de Strategy). Acciones solo desde 2025-06-30 (variante 2, n corto). "
                  "Dilución pre-2025 absorbida por la media móvil de 180 sesiones. Reflexividad documentada."))
