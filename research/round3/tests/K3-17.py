"""K3-17 — Premium/discount de ETF spot de BTC vs NAV (NAV RECONSTRUIDO).

Limitación declarada: los NAV oficiales históricos de IBIT/FBTC viven en páginas de emisores sin API (iShares devuelve una
SPA de 1.4 MB sin CSV de NAV; Yahoo solo da navPrice vía quote con crumb, no histórico). Se reconstruye el premium como
ln(cierre ETF) − ln(BTC a las 16:00 ET) − mediana móvil 60 sesiones de esa diferencia (la mediana absorbe el BTC por
acción, que decae con la comisión). Es ruidoso: el ETF cierra 16:00 ET y la referencia NAV usa el BRR/NY 4 pm; se usa el
cierre de la vela 1h de Binance que termina a las 16:00 ET como proxy.

Diseño fijado ANTES de mirar resultados:
- Premium promedio de IBIT y FBTC (conocido al cierre, 16:00 ET); decisión en la barra diaria siguiente.
- Mecanismo +1: premium > 0 (demanda institucional no trasladada) -> spot sube. Horizontes 1D, 2D (ficha) y 3D; primario 1D.
- Control: retorno de la propia sesión del ETF (momentum trivial) y retorno BTC 1d de la sesión.
- Variantes: (1) premium promedio [primaria]; (2) solo IBIT; (3) z60 del premium promedio.
- Historia desde 2024-01-11 (~680 sesiones) -> power limitado.
"""
import _t3 as t
import numpy as np
import pandas as pd
from harness.align import asof
from harness.data import tradfi

ID, TITLE = "K3-17", "ETF Premium/Discount to NAV (NAV reconstruido)"
ibit, fbtc = tradfi.daily("IBIT"), tradfi.daily("FBTC")
p1h, px, fr = t.btc("1h"), t.btc("1d"), t.funding()


def prem(d):
    b = asof(p1h, d.index).to_numpy()
    r = np.log(d["close"].to_numpy() / b)
    r = pd.Series(r, index=d.index)
    return r - r.rolling(60, min_periods=30).median()


pi, pf = prem(ibit), prem(fbtc)
pavg = pd.concat([pi, pf], axis=1).mean(axis=1).dropna()
zavg = ((pavg - pavg.rolling(60).mean()) / pavg.rolling(60).std()).dropna()
etf_ret = np.log(ibit["close"]).diff()
btc_ret = pd.Series(np.log(asof(p1h, ibit.index).to_numpy()), index=ibit.index).diff()
kw = dict(close=px, horizons=["1D", "2D", "3D"], primary="1D", expected_sign=1, controls={"etf_ret": etf_ret, "btc_ret_session": btc_ret}, n_perm=5000, funding=fr)
rule = lambda s: np.where(s > 0.001, 1.0, np.where(s < -0.001, -1.0, 0.0))  # noqa: E731
variants = [
    {"name": "premium_avg", "primary": True, "description": "premium promedio IBIT/FBTC (NAV reconstruido)", "result": t.battery.continuous(pavg, rule=rule, hold="1D", **kw)},
    {"name": "premium_ibit", "description": "solo IBIT", "result": t.battery.continuous(pi.dropna(), **kw)},
    {"name": "z60_premium", "description": "z60 del premium promedio", "result": t.battery.continuous(zavg, **kw)},
]
t.finalize(ID, TITLE, variants, [t.src(t.SRC_YAHOO("IBIT"), ibit), t.src(t.SRC_YAHOO("FBTC"), fbtc), t.src(t.SRC_BINANCE, px), t.src(t.SRC_FUND, fr),
           {"name": "iShares IBIT NAV (intentado)", "url": "https://www.ishares.com/us/products/333011/ishares-bitcoin-trust-etf", "range": "SPA sin CSV de NAV histórico"}],
           notes="NAV RECONSTRUIDO (ver docstring); el veredicto aplica al premium reconstruido. n≈680 sesiones.")
