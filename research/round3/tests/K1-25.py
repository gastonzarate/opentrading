"""K1-25 — Convexidad de liquidación: leverage efectivo agregado en Hyperliquid, PROXY top-N (sin universo completo de wallets).

Ficha: docs/research/round3/k1-derivados.md §K1-25. Mismo panel (>=100 wallets) y limitaciones que K1-15 (ver su docstring).
Proxy de leverage efectivo = nocional bruto del panel (|pos|*precio, BTC+ETH) / equity ACTUAL de las wallets (accountValue del
leaderboard): el denominador es constante (el margen histórico no es observable), así que la serie es nocional bruto normalizado.
Diseño fijado ANTES de mirar resultados:
- Señal: percentil expansivo (mín. 14 d) del proxy. Hipótesis: leverage alto => MAYOR movimiento absoluto fwd (expected_sign=+1).
- Primaria: BTC, objetivo |ret| fwd (abs_proxy 1h) a 4h/1D/2D (primaria 1D), IC parcial controlando rv.
- Variantes: sesgo contrarian al lado apalancado (net/gross vs retorno fwd, expected -1, short si > 0.5, hold 1D); ETH vs |ret|.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from _hl_proxy import concentration, load_panel  # noqa: E402
from _t2util import abs_proxy  # noqa: E402

from harness import battery, verdict  # noqa: E402
from harness.data import binance  # noqa: E402

ID, TITLE = "K1-25", "Convexidad de liquidación: leverage agregado en Hyperliquid [PROXY top-N, sin universo completo de wallets]"
sample = pd.read_parquet("/Users/gaston/.cache/opentrading-research/t2/hl_sample.parquet")


def pct(s):
    return s.expanding(min_periods=336).apply(lambda x: (x[:-1] < x[-1]).mean() if len(x) > 1 else np.nan, raw=True)


def build(coin):
    px = binance.klines(coin + "USDT", "1h", "um", start="2025-06-01")["close"]
    pos, used, tstart = load_panel(coin, px)
    c = concentration(pos, px)
    eq = sample.loc[used, "account_value"].sum()
    return px, c, used, tstart, eq


pxb, cb, used, tstart, eq = build("BTC")
pxe, ce, _, _, _ = build("ETH")
common = dict(horizons=["4h", "1D", "2D"], primary="1D", n_perm=2000, vol_window=168)
lev_b = (cb["gross"] / eq)
lev_all = (cb["gross"].add(ce["gross"], fill_value=0) / eq)
variants = [
    {"name": "BTC_lev_abs", "primary": True, "description": "leverage proxy (BTC+ETH gross/equity) percentil vs |ret| BTC fwd 1D (+1)",
     "result": battery.continuous(pct(lev_all).dropna(), abs_proxy(pxb), expected_sign=1, **common)},
    {"name": "BTC_skew_ret", "description": "net/gross BTC vs retorno BTC (-1), short si >0.5",
     "result": battery.continuous((cb["net"] / cb["gross"].replace(0, np.nan)).dropna(), pxb, expected_sign=-1,
                                  rule=lambda s: np.where(s > 0.5, -1, np.where(s < -0.5, 1, 0)), hold="1D", **common)},
    {"name": "ETH_lev_abs", "description": "leverage proxy vs |ret| ETH fwd 1D (+1)",
     "result": battery.continuous(pct(lev_all).dropna(), abs_proxy(pxe), expected_sign=1, **common)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(
    ID, TITLE, variants=variants, tester="T2",
    data_sources=[
        {"name": "Hyperliquid leaderboard (stats-data): accountValue", "url": "https://stats-data.hyperliquid.xyz/Mainnet/leaderboard", "range": "snapshot actual"},
        {"name": "Hyperliquid info API userFillsByTime", "url": "https://api.hyperliquid.xyz/info",
         "range": f"{len(used)} wallets, panel desde {tstart:%Y-%m-%d %H:%M} hasta {pxb.index[-1]:%Y-%m-%d}"},
        {"name": "Binance USDT-M klines 1h", "url": "https://data.binance.vision/?prefix=data/futures/um/monthly/klines/", "range": "2025-06.."}],
    notes=(f"PROXY top-N (sin universo completo de wallets): {len(used)} wallets por estado actual, ventana ~{(pxb.index[-1]-tstart).days} días. "
           "El margen histórico no es observable: leverage = nocional bruto/equity actual (denominador constante). Sólo BTC y ETH. "
           "Un null no refuta la hipótesis con margen real."))
print(doc["verdict"], doc["verdict_reasons"])
