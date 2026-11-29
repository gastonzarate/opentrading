"""K3-22 — Spillover de la apertura de Wall Street -> BTC.

Diseño fijado ANTES de mirar resultados:
- Señal (apertura): gap SPY = ln(open_t / close_{t−1}) con el open de la sesión regular (Yahoo 1d). Conocido desde las
  09:30 ET; decisión conservadora en 09:45 ET (cierre de la vela 15m de Binance que termina a 09:45 ET).
  BTC: forward 1H, 2H, 4H desde la decisión; primario 2H; mecanismo +1 (BTC hereda el tono de equities).
- Variante cierre: retorno SPY open→close de la sesión (conocido a las 16:00 ET, decisión 16:00 ET) -> BTC fwd 2H (+1).
- Variante tercera: gap NDX en lugar de SPY.
- Control de causalidad / placebo: (a) IC del mismo gap contra el movimiento de BTC ANTERIOR (cierre previo→09:30 ET,
  asociación contemporánea de beta, no predictiva) para ver cuánto del IC es co-movimiento previo; (b) permutación de
  días del test estándar. Los fines de semana no tienen gap (bolsa cerrada) -> placebo por hora falsa: mismo gap con
  decisión +12 h (el efecto debería decaer, no persistir).
"""
import _t3 as t
import numpy as np
import pandas as pd
from harness import stats
from harness.align import asof, forward_return
from harness.data import tradfi

ID, TITLE = "K3-22", "US Equity Open/Close Spillover"
c15, px, fr = t.btc("15m"), t.btc("1d"), t.funding()
spy, ndx = tradfi.daily("SPY"), tradfi.daily("^NDX")


def gap(d):
    g = np.log(d["open"] / d["close"].shift(1))
    s = g.copy(); s.index = d["open_at"] + pd.Timedelta("15min")  # 09:45 ET
    return s.dropna()


def oc(d):
    return np.log(d["close"] / d["open"])


g_spy, g_ndx = gap(spy), gap(ndx)
oc_spy = oc(spy)  # índice close_at (16:00 ET)
kw = dict(close=c15, horizons=["1H", "2H", "4H"], primary="2H", expected_sign=1, decision="on_update", n_perm=5000, funding=fr)
rule = lambda s: np.where(s > 0.003, 1.0, np.where(s < -0.003, -1.0, 0.0))  # noqa: E731
variants = [
    {"name": "spy_gap_open", "primary": True, "description": "gap SPY -> BTC 2H desde 09:45 ET", "result": t.battery.continuous(g_spy, rule=rule, hold="2H", **kw)},
    {"name": "spy_oc_close", "description": "SPY open→close -> BTC 2H desde 16:00 ET", "result": t.battery.continuous(oc_spy, rule=rule, hold="2H", **kw)},
    {"name": "ndx_gap_open", "description": "gap NDX -> BTC 2H", "result": t.battery.continuous(g_ndx, **kw)},
]
# controles/placebos fuera de la primaria
dec = g_spy.index
fw = forward_return(c15, dec, "2H").to_numpy()
prev = np.log(asof(c15, dec - pd.Timedelta("15min")).to_numpy() / asof(c15, dec - pd.Timedelta("15min") - pd.Timedelta("17h30m")).to_numpy())
fw_s = pd.Series(fw, index=dec)
ic_future = stats.spearman(g_spy[fw_s.notna()], fw_s.dropna())
shift_dec = dec + pd.Timedelta("12h")
fw12 = pd.Series(forward_return(c15, shift_dec, "2H").to_numpy(), index=dec)
ic12 = stats.spearman(g_spy[fw12.notna()], fw12.dropna())
pre = pd.Series(prev, index=dec)
ic_pre = stats.spearman(g_spy[pre.notna()], pre.dropna())
extra = {"ic_gap_vs_fwd2h": ic_future, "ic_gap_vs_fwd2h_shifted_plus12h(placebo)": ic12, "ic_gap_vs_preopen_btc_move(contemporaneous)": ic_pre}
variants[0]["result"]["controls_extra"] = extra
t.finalize(ID, TITLE, variants, [t.src(t.SRC_YAHOO("SPY"), spy), t.src(t.SRC_YAHOO("^NDX"), ndx),
           t.src({"name": "Binance spot BTCUSDT 15m", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/BTCUSDT/15m/"}, c15), t.src(t.SRC_FUND, fr)],
           notes=f"Controles: {extra}. Open de Yahoo = primer print regular; decisión 15 min después. Pata 2H operable. Lectura: el IC es significativo pero con signo INVERTIDO (reversión, no continuación) y el placebo +12h da prácticamente el mismo IC -> no es un efecto específico de la apertura; REFUTADA como spillover.")
