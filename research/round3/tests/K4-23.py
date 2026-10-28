"""K4-23 — Proximidad al cap de OI en perps DEX (GMX v2 / Hyperliquid).

Ficha: docs/research/round3/k4-defi-lag.md §K4-23.
Alcance real de datos (declarado):
- GMX v2: OI long/short horario (subgraph, desde 2023-07) y valor del pool horario (desde 2023-09). El cap
  efectivo de GMX v2 es min(maxOpenInterest, openInterestReserveFactor x poolValue); los históricos de esos
  parámetros NO están en el subgraph (solo el valor actual: maxOI ~141.7 M USD, hoy OI ~10 M => 7 %).
  Proxy = OI_long / poolValue (utilización del pool), que es lo que mueve el cap por reserve factor.
- Hyperliquid: la API pública no trae OI histórico ni caps (solo snapshot de metaAndAssetCtxs); S3 archive es
  requester-pays y 0xarchive/Dwellir son de pago (ver results/T2.md). Esa mitad queda DATA-GATED.
Diseño fijado ANTES de mirar resultados:
- Señal: z causal (30d) de util_long = OI_long/poolValue, activa solo si el pool está long-skew
  ((L-S)/(L+S) > 0); si no, 0. Hipótesis: techo mecánico => retorno fwd NEGATIVO (expected_sign=-1).
- Primaria: BTC, horizontes 1D/2D/3D (primaria 1D), IC parcial controlando rv y funding CEX; regla short si z>1, hold 1D.
- Variantes: ETH; BTC con util_long sin condicionar por skew.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402

from harness import battery, verdict  # noqa: E402
from harness.data import binance, gmx  # noqa: E402

ID, TITLE = "K4-23", "Proximidad al cap de OI en perps DEX (GMX utilización del pool)"
rule = lambda s: np.where(s > 1, -1, 0)  # noqa: E731


def run(coin, cond=True, primary=False):
    mk = gmx.market_address(coin)
    oi = gmx.open_interest(mk)
    pv = gmx.pool_value(mk)["lastPoolValue"]
    d = oi.join(pv, how="inner")
    d = d[(d["lastPoolValue"] > 0) & ((d.iloc[:, 0] + d.iloc[:, 1]) > 0)]
    util = d["longOpenInterestUsd"] / d["lastPoolValue"]
    skew = (d["longOpenInterestUsd"] - d["shortOpenInterestUsd"]) / (d["longOpenInterestUsd"] + d["shortOpenInterestUsd"])
    z = ((util - util.rolling(720).mean()) / util.rolling(720).std()).dropna()
    sig = z.where(skew.reindex(z.index) > 0, 0.0) if cond else z
    px = binance.klines(coin + "USDT", "1h", "um", start="2023-06-01")["close"]
    fr = binance.funding_rate(coin + "USDT", "um")
    v = {"name": f"{coin}_{'skew' if cond else 'plain'}", "description": f"{coin} util_long z30d {'x skew>0' if cond else 'sin skew'}",
         "result": battery.continuous(sig, px, horizons=["1D", "2D", "3D"], primary="1D", expected_sign=-1,
                                      controls={"cex_funding": fr.rolling(3).mean()}, rule=rule, hold="1D", funding=fr,
                                      n_perm=2000, vol_window=168)}
    if primary:
        v["primary"] = True
    return v, d, util, mk


v1, d, util, mk = run("BTC", True, True)
variants = [v1, run("ETH", True)[0], run("BTC", False)[0]]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(
    ID, TITLE, variants=variants, tester="T2",
    data_sources=[
        {"name": "GMX v2 subgraph: fundingBalanceOiSnapshots + cumulativePoolValues", "url": gmx.URL,
         "range": f"{d.index[0]:%Y-%m-%d}..{d.index[-1]:%Y-%m-%d}, mercado {mk}"},
        {"name": "GMX marketInfos (cap actual, solo snapshot)", "url": gmx.URL, "range": "actual"},
        {"name": "Binance USDT-M klines 1h + fundingRate", "url": "https://data.binance.vision/?prefix=data/futures/um/monthly/",
         "range": "2023-06.."}],
    notes=(f"Utilización media BTC long {util.mean():.2%}, máx {util.max():.2%}: el cap casi nunca se acerca (techo mecánico poco "
           "vinculante en GMX). Cap histórico no observable => proxy de utilización. Hyperliquid DATA-GATED (sin OI/caps históricos gratis)."))
print(doc["verdict"], doc["verdict_reasons"])
