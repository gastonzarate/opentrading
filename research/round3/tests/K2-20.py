"""K2-20 — NPM Dependency-Release Pre-Catalyst (major bump de SDK oficial).

Ficha: docs/research/round3/k2-timing-metadata.md §K2-20.
Diseño fijado ANTES de mirar resultados:
- Eventos: publicación (time[version] del registro npm) de versiones X.0.0 (X>=1) de SDKs/librerías cliente oficiales de
  protocolos (lista en sources.NPM_PACKAGES, 27 tokens candidatos; ETH excluida de la primaria porque ethers/viem/web3
  no son del protocolo). Sin PyPI/crates.io (la ficha los menciona; npm cubre la mayoría de los SDKs cripto).
- Retorno anormal de {TOKEN}USDT spot 1d menos BTC. Entrada en el primer cierre diario >= 24 h tras la publicación.
- Primaria: [24h, 15d] signo +1 (anuncio comercial posterior). Variantes: [24h, 31d]; incluyendo ETH; [24h, 8d].
- Placebo por token (régimen BTC), fecha común por cluster. N~60-80: potencia moderada.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import pandas as pd  # noqa: E402

from harness import verdict  # noqa: E402
from t5 import panel, sources  # noqa: E402

ID, TITLE = "K2-20", "NPM major-release de SDK oficial -> retorno 14d"
ev_all = sources.npm_major_releases()
toks = sorted(ev_all["token"].unique())
got, err = sources.prefetch_klines([(f"{t}USDT", "1d", "spot", None, None) for t in toks] + [("BTCUSDT", "1d", "spot", None, None)])
btc = got.pop(("BTCUSDT", "spot"))
prices = {t: got[(f"{t}USDT", "spot")] for t in toks if (f"{t}USDT", "spot") in got}
ev_all = ev_all[ev_all["token"].isin(prices)]
# solo eventos con >=30 días de historia de precio del token
ev_all = ev_all[ev_all.apply(lambda r: r["t"] > prices[r["token"]].index[0] + pd.Timedelta("40D"), axis=1)]
ev = ev_all[ev_all["token"] != "ETH"]
print("eventos primaria:", len(ev), "tokens:", ev["token"].nunique(), "con ETH:", len(ev_all), "errores:", err)
kw = dict(benchmark=btc, expected_sign=1, n_placebo=5000, match_hour=False, min_events=8)
variants = [
    {"name": "major_24h_15d", "primary": True, "description": "[24h,15d] sin ETH", "result": panel.panel_event(prices, ev, "24h", "360h", **kw)},
    {"name": "major_24h_31d", "description": "[24h,31d]", "result": panel.panel_event(prices, ev, "24h", "744h", **kw)},
    {"name": "major_24h_8d", "description": "[24h,8d]", "result": panel.panel_event(prices, ev, "24h", "192h", **kw)},
    {"name": "major_con_ETH", "description": "[24h,15d] incluyendo ethers/viem/web3", "result": panel.panel_event(prices, ev_all, "24h", "360h", **kw)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(
    ID, TITLE, variants=variants, tester="T5",
    data_sources=[{"name": "npm registry (time por versión)", "url": "https://registry.npmjs.org/", "range": f"{ev['t'].min():%Y-%m-%d}..{ev['t'].max():%Y-%m-%d} ({len(ev)} majors)"},
                  {"name": "Binance spot 1d {TOKEN}USDT", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/", "range": "2017-..hoy"}],
    notes=("Selección de paquetes hecha a mano (puede omitir SDKs oficiales relevantes y sesgar a tokens con SDK en JS). PyPI y crates.io no "
           "incluidos. Granularidad diaria: el precio de entrada es el cierre diario siguiente a las 24 h."))
print(doc["verdict"], doc["verdict_reasons"])
