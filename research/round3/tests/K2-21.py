"""K2-21 — Wikipedia Pageview Pre-Spike.

Ficha: docs/research/round3/k2-timing-metadata.md §K2-21.
Diseño fijado ANTES de mirar resultados:
- Señal: z-score causal de log(pageviews diarios 'user') del artículo del activo: media de 3 días
  vs media/desvío de los 90 días previos. available_at = fin del día + 12 h (ver sources).
- Primaria: BTC ('Bitcoin'), IC -> retorno forward 3D del cierre diario spot, signo +1,
  no solapado + permutación + OOS + control por vol y por retorno pasado de 7D (descarta que
  la atención solo siga al precio).
- Variantes: horizonte 7D, ETH, SOL, XRP, DOGE, BNB (cada uno suma a n_variants).
- Regla P&L: long 3D si z > 1.5, short 3D si z < -1.5.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from harness import battery, verdict  # noqa: E402
from harness.data import binance  # noqa: E402
from t5 import sources  # noqa: E402

ID, TITLE = "K2-21", "Wikipedia Pageview Pre-Spike"
ASSETS = {"BTC": ("Bitcoin", "BTCUSDT"), "ETH": ("Ethereum", "ETHUSDT"), "SOL": ("Solana_(blockchain_platform)", "SOLUSDT"),
          "XRP": ("Ripple_(payment_protocol)", "XRPUSDT"), "DOGE": ("Dogecoin", "DOGEUSDT"), "BNB": ("BNB", "BNBUSDT")}


def build(asset):
    art, sym = ASSETS[asset]
    px = binance.klines(sym, "1d", "spot")["close"]
    pv = np.log(sources.wikipedia_pageviews(art))
    s3 = pv.rolling(3).mean()
    base = pv.shift(3)  # ventana previa sin solape con los 3 días actuales
    z = (s3 - base.rolling(90).mean()) / base.rolling(90).std()
    ret7 = np.log(px / px.shift(7))  # retorno pasado, conocido en el cierre de cada vela
    return px, z.dropna(), ret7.dropna()


rule = lambda s: np.where(s > 1.5, 1, np.where(s < -1.5, -1, 0))  # noqa: E731
variants = []
for a in ASSETS:
    px, z, ret7 = build(a)
    kw = dict(close=px, horizons=["3D", "7D"], expected_sign=1, controls={"ret7": ret7}, n_perm=2000, rule=rule, hold="3D")
    variants.append({"name": f"{a}_3D", "primary": a == "BTC",
                     "description": f"{a} z-pageviews -> fwd 3D (control vol + ret7)",
                     "result": battery.continuous(z, primary="3D", **kw)})
    if a == "BTC":
        variants.append({"name": "BTC_7D", "description": "BTC fwd 7D",
                         "result": battery.continuous(z, primary="7D", **kw)})
        btc_px = px
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(
    ID, TITLE, variants=variants, tester="T5",
    data_sources=[
        {"name": "Wikimedia Pageviews API (en.wikipedia, user, daily)",
         "url": "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/Bitcoin/daily/20150701/20261028",
         "range": "2015-07..hoy"},
        {"name": "Binance spot 1d", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/", "range": "2017-08..hoy"}],
    notes=("Panel de 6 activos testeados por separado (n_variants cuenta todos; Bonferroni). Control extra: IC parcial "
           "con retorno pasado 7D en partial_all_controls. Artículos: Bitcoin, Ethereum, Solana_(blockchain_platform), "
           "Ripple_(payment_protocol), Dogecoin, BNB. Primaria BTC p=0.11 no solapado (HAC t=2.0 solo solapado). "
           "ETH_3D tuvo p=0.043 nominal (IC 0.062, OOS +0.046) pero 1 de 7 variantes, no sobrevive Bonferroni: hallazgo exploratorio, no EDGE."))
print(doc["verdict"], doc["verdict_reasons"])
