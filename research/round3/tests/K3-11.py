"""K3-11 — Pendiente de la curva CME (contango/backwardation institucional) — PROXY: basis anualizado del front.

Limitación declarada: cmegroup.com bloquea scraping (403) y no hay histórico por contrato gratis (Yahoo solo ofrece los
contratos vigentes y la serie continua BTC=F, que es el front). Por eso la pendiente next−front no se puede construir;
se usa el basis anualizado del contrato front vs spot, ann = ln(F/S)·365/DTE, con DTE hasta el último viernes del mes.
Validación del calendario: el basis medio sube monótonamente con DTE (≈0 en DTE≤5, +0.31 % en DTE 20-31).

Diseño fijado ANTES de mirar resultados:
- Señal: z-score de 180 sesiones del basis anualizado, solo con DTE ≥ 7 (cerca del vencimiento el cociente explota y
  Yahoo puede ya haber rotado). Conocido a las 17:05 ET. Contrarian: contango extremo -> retorno forward negativo
  (expected_sign = −1). Horizontes 5D, 10D, 15D; primario 10D. each_bar.
- Controles: funding Binance medio 7d y basis spot-perp de Binance (F3, null en rondas previas) para ver si el
  componente CME aporta algo distinto.
- Variantes: (1) z180 [primaria]; (2) basis anualizado en nivel; (3) z180 de basis sin anualizar (ln F/S).
"""
import _t3 as t
import numpy as np
import pandas as pd
from harness import stats
from harness.data import binance

ID, TITLE = "K3-11", "CME Basis Term-Structure Slope (proxy: basis anualizado front)"
b = t.cme_front_basis()
ok = b["dte"] >= 7
ann = b["ann"].where(ok)
z = lambda s, n: (s - s.rolling(n, min_periods=n // 2).mean()) / s.rolling(n, min_periods=n // 2).std()  # noqa: E731
z_ann, z_raw = z(ann, 180), z(b["basis"].where(ok), 180)
px, fr = t.btc("1d"), t.funding()
um = binance.klines("BTCUSDT", "1d", "um")["close"]
f3 = np.log(um / px.reindex(um.index)).rolling(3).mean()  # basis spot-perp binance (F3)
kw = dict(close=px, horizons=["5D", "10D", "15D"], primary="10D", expected_sign=-1, controls={"funding_7d": fr.rolling(21).mean(), "f3_spot_perp": f3}, n_perm=5000, funding=fr)
rule = lambda s: np.where(s > 1, -1.0, np.where(s < -1, 1.0, 0.0))  # noqa: E731
variants = [
    {"name": "z180_ann_basis", "primary": True, "description": "z180 del basis anualizado front; contango extremo -> fade", "result": t.battery.continuous(z_ann.dropna(), rule=rule, hold="10D", **kw)},
    {"name": "ann_basis_level", "description": "basis anualizado en nivel", "result": t.battery.continuous(ann.dropna(), **kw)},
    {"name": "z180_raw_basis", "description": "z180 del ln(F/S)", "result": t.battery.continuous(z_raw.dropna(), **kw)},
]
t.finalize(ID, TITLE, variants, [t.src(t.SRC_YAHOO("BTC=F"), b), t.src(t.SRC_BINANCE, px), t.src(t.SRC_FUND, fr),
           {"name": "CME settlements — intentado", "url": "https://www.cmegroup.com/markets/cryptocurrencies/bitcoin/bitcoin.settlements.html", "range": "403 IP bloqueada"}],
           notes="Riesgo de roll: BTC=F es continuo front-month; el contrato se asume rotado en el último viernes del mes (validado: basis medio ≈0 con DTE≤5 y +0.31 % con DTE 20-31). PROXY: front/spot anualizado, no next−front. Controles funding_7d y F3 (spot-perp Binance) en partial_all_controls. Lectura: el IC es POSITIVO (contango alto precede retornos mayores, tendencia/régimen), contrario al fade del mecanismo; p=0.035 bruto, p_adj Bonferroni(3)=0.106 y el fade pierde dinero (Sharpe<0). Refutada como señal contrarian.")
