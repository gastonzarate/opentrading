"""K2-01 — Delisting Forced-Exit Drift (Binance spot).

Ficha: docs/research/round3/k2-timing-metadata.md §K2-01.
Diseño fijado ANTES de mirar resultados:
- Eventos: anuncios 'Binance Will Delist A, B, C on YYYY-MM-DD' del CMS público de Binance
  (catálogo 161). t = releaseDate del anuncio (instante público). Un evento por token; los tokens
  de un mismo anuncio forman un cluster (el placebo sortea una fecha común por cluster).
  Cobertura: el catálogo 161 empieza en 2022-02; 2019-2021 NO está en esa fuente (ver notas).
- Retorno anormal = log(token/USDT) - log(BTC/USDT) spot 1h (tokens sin velas USDT se descartan).
- Primaria (corregida, ver abajo): short en [1h, +144h] (la baja efectiva llega >= 6 días después), signo -1,
  placebo emparejado por token, régimen BTC 200dMA y hora UTC, n=5000.
- Variantes: ver lista en el código (latencias 6h/24h, referencia [0h,144h], post-baja [144h,312h]).
- P&L: short por evento, 0.08 % RT, sin funding (spot; el short real requeriría perp o margen).
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import pandas as pd  # noqa: E402

from harness import verdict  # noqa: E402
from harness.data import binance  # noqa: E402
from harness.http import NotFound  # noqa: E402
from t5 import panel, sources  # noqa: E402

ID, TITLE = "K2-01", "Delisting Forced-Exit Drift (Binance spot)"
ev = sources.binance_spot_delistings()
btc = binance.klines("BTCUSDT", "1h", "spot")["close"]
prices, missing = {}, []
for tok in sorted(ev["token"].unique()):
    try:
        k = binance.klines(f"{tok}USDT", "1h", "spot")
        prices[tok] = k["close"]
    except Exception as exc:  # símbolo sin USDT o sin dump
        missing.append((tok, type(exc).__name__))
ev = ev[ev["token"].isin(prices)].reset_index(drop=True)
print("eventos con velas:", len(ev), "tokens:", len(prices), "sin datos:", missing)

kw = dict(benchmark=btc, expected_sign=-1, n_placebo=5000)
# CORRECCIÓN DE DISEÑO (post-hoc, declarada): la primera corrida usó [0h,144h] como primaria. Diagnóstico
# posterior: 0h toma el último cierre 1h <= t, o sea un precio de hasta 59 min ANTES del anuncio, y el -19 %
# medio ocurre en la primera hora. No es operable. La primaria pasa a [1h,144h] (primer cierre posterior al
# anuncio: causal). La variante original queda listada como referencia no ejecutable y cuenta en Bonferroni.
variants = [
    {"name": "short_1h_144h", "primary": True, "description": "short desde el 1er cierre 1h posterior al anuncio hasta +144h",
     "result": panel.panel_event(prices, ev, "1h", "144h", **kw)},
    {"name": "short_1h_72h", "description": "[1h,72h]", "result": panel.panel_event(prices, ev, "1h", "72h", **kw)},
    {"name": "short_6h_144h", "description": "[6h,144h] (entrada con 6 h de latencia)", "result": panel.panel_event(prices, ev, "6h", "144h", **kw)},
    {"name": "short_24h_144h", "description": "[24h,144h] (entrada al día siguiente)", "result": panel.panel_event(prices, ev, "24h", "144h", **kw)},
    {"name": "ref_0_144h_NO_EJECUTABLE", "description": "[0h,144h] con precio de entrada previo al anuncio (referencia)",
     "result": panel.panel_event(prices, ev, "0h", "144h", **kw)},
    {"name": "post_144_312h", "description": "[144h,312h] tras la baja", "result": panel.panel_event(prices, ev, "144h", "312h", **kw)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(
    ID, TITLE, variants=variants, tester="T5",
    data_sources=[
        {"name": "Binance CMS anuncios de delisting (catálogo 161)",
         "url": "https://www.binance.com/bapi/composite/v1/public/cms/article/list/query?type=1&catalogId=161",
         "range": f"{ev['t'].min():%Y-%m-%d}..{ev['t'].max():%Y-%m-%d} ({ev['t'].nunique()} anuncios, {len(ev)} token-eventos)"},
        {"name": "Binance spot 1h {TOKEN}USDT + BTCUSDT", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/",
         "range": "2022-02..hoy"}],
    notes=(f"Cobertura limitada a 2022-02+ (el CMS no expone delistings previos); tokens sin par USDT/dump: {missing}. "
           "Eventos agrupados por anuncio (cluster) con placebo de fecha común. Retorno anormal vs BTC. "
           "Pendiente a futuro: 2019-2021 vía Wayback de /support/announcement. HALLAZGO: ~60 % del CAR de la referencia [0h,144h] (-47 %) ocurre en la 1ª hora tras el anuncio (-19 % medio, no operable); desde +1h el drift sigue (-29 % en 5 días, hit 78 %) pero NO sobrevive la normalización por vol (p=0.088). Operabilidad: son microcaps ilíquidas, el short spot requiere margen/perp (solo algunos tienen perp) y el costo real supera el 0.08 % RT asumido; el Sharpe 3.4 es de eventos con n=120 en 38 anuncios (cluster)."))
print(doc["verdict"], doc["verdict_reasons"])
