"""Helpers comunes de T3 (macro / TradFi / calendario). No es una hipótesis."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from harness import battery, verdict  # noqa: E402,F401
from harness.align import asof, realized_vol  # noqa: E402,F401
from harness.data import binance  # noqa: E402

SRC_BINANCE = {"name": "Binance spot BTCUSDT klines", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/BTCUSDT/"}
SRC_FUND = {"name": "Binance USDT-M fundingRate BTCUSDT",
            "url": "https://data.binance.vision/?prefix=data/futures/um/monthly/fundingRate/BTCUSDT/"}
SRC_YAHOO = lambda sym: {"name": f"Yahoo Finance chart {sym}", "url": f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}"}  # noqa: E731
TESTER = "T3"


def btc(interval="1d"):
    return binance.klines("BTCUSDT", interval, "spot")["close"]


def funding():
    return binance.funding_rate("BTCUSDT", "um")


def rng(s):
    return f"{s.index[0]:%Y-%m-%d}..{s.index[-1]:%Y-%m-%d}"


def src(base, s):
    d = dict(base)
    d["range"] = rng(s)
    return d


def absmove_clock(close):
    """Reloj sintético P=exp(cumsum|r|): forward_return(P,t,h) = suma de |r| en (t,t+h] = movimiento absoluto
    realizado. Permite pasar la batería de IC a hipótesis sobre VOLATILIDAD."""
    r = np.log(close).diff().abs().fillna(0.0)
    return np.exp(r.cumsum())


def prior_absmove(close, window):
    """Movimiento absoluto realizado de las últimas `window` barras (conocido en t): control por vol."""
    return np.log(close).diff().abs().rolling(window).sum()


def vol_continuous(signal, close, horizons, bars_per_h, **kw):
    """battery.continuous sobre el reloj de movimiento absoluto. bars_per_h: {horizonte: n barras} para el control
    de vol previa del mismo largo. El 'partial' usado por el veredicto pasa a ser el que controla vol rv + vol previa."""
    clock = absmove_clock(close)
    ctrl = {f"prior_abs_{h}": prior_absmove(close, n) for h, n in bars_per_h.items()}
    res = battery.continuous(signal, clock, horizons, controls=ctrl, **kw)
    for h in horizons:
        hr = res["horizons"][h]
        if hr.get("partial_all_controls"):
            hr["partial"] = hr["partial_all_controls"]
    res["vol_target"] = True
    return res


def finalize(hid, title, variants, data_sources, notes, vol_type=False, **kw):
    """write_result; si la hipótesis es de volatilidad (sin P&L direccional) y TODO lo demás pasa, EDGE por override."""
    auto, reasons, checks = verdict.auto_verdict(next(v for v in variants if v.get("primary"))["result"], len(variants))
    override = reason = None
    if vol_type and auto == verdict.WEAK and checks.get("p_adj_bonferroni", 1) < 0.05 and checks.get("sign_matches_mechanism") \
            and checks.get("oos_ok") and checks.get("vol_ok") and not checks.get("pnl_ok"):
        override, reason = verdict.EDGE, ("hipótesis de volatilidad/régimen: no hay regla direccional con P&L; el resto de "
                                          "criterios (Bonferroni, signo, OOS, control de vol previa) se cumple")
    doc = verdict.write_result(hid, title, variants=variants, data_sources=data_sources, notes=notes, tester=TESTER,
                               override=override, override_reason=reason, **kw)
    print(hid, doc["verdict"], doc["verdict_reasons"])
    for v in variants:
        print("  ", v["name"], verdict.summarize(v["result"]))
    return doc
