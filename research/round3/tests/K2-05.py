"""K2-05 — GitHub Release-Cadence Pre-Mainnet.

Ficha: docs/research/round3/k2-timing-metadata.md §K2-05.
Diseño fijado ANTES de mirar resultados:
- Señal: para cada protocolo (18 L1/L2 con repo oficial público), z de la tasa de tags de versión en los últimos 14 d
  frente a la tasa base de los 365 d previos (z = (n14 - base14) / sqrt(base14 + 1), Poisson). Tags de
  `git for-each-ref` de un clon treeless (sin API/token, sin BigQuery: GH Archive solo agrega actividad sin releases
  para tags). available_at = fecha del tag + 1 día (retraso push/tag).
- Retorno anormal forward vs BTC del spot USDT diario; IC pooled por fecha (Spearman sobre rangos demediados por fecha),
  ventanas SIN solapar (paso = horizonte), signo esperado +1 (más releases -> catalizador).
- Primaria: horizonte 14D. Variantes: 7D, 30D, y solo tags finales (sin rc/alpha/beta).
- Permutación dentro de cada fecha (1000 réplicas), OOS 60/40 por fechas, IC parcial controlando por vol 30 d,
  P&L long z>0.7 / short z<-0.7 con 0.08 % RT.
- GH Archive/BigQuery (commits a ramas de release) NO se usó: ver notas.
"""
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from harness import verdict  # noqa: E402
from t5 import panel_ic, sources  # noqa: E402

ID, TITLE = "K2-05", "GitHub Release-Cadence Pre-Mainnet (tags)"
SYM = {"ETH": "ETHUSDT", "AVAX": "AVAXUSDT", "ADA": "ADAUSDT", "NEAR": "NEARUSDT", "ATOM": "ATOMUSDT", "BNB": "BNBUSDT",
       "MATIC": "MATICUSDT", "LINK": "LINKUSDT", "ALGO": "ALGOUSDT", "LTC": "LTCUSDT", "DOGE": "DOGEUSDT", "XRP": "XRPUSDT",
       "FIL": "FILUSDT", "TRX": "TRXUSDT", "XLM": "XLMUSDT", "ETC": "ETCUSDT", "ARB": "ARBUSDT"}
got, err = sources.prefetch_klines([(s, "1d", "spot", None, None) for s in SYM.values()] + [("BTCUSDT", "1d", "spot", None, None)])
btc = got.pop(("BTCUSDT", "spot"))
prices = {t: got[(s, "spot")] for t, s in SYM.items() if (s, "spot") in got}
VERSION = re.compile(r"^(?:[A-Za-z\-_]*)v?\d+\.\d+")
PRE = re.compile(r"(rc|alpha|beta|dev|test|pre)", re.I)


def cadence_signal(tags: pd.DataFrame, finals_only: bool) -> pd.Series:
    t = tags[tags["tag"].map(lambda x: bool(VERSION.match(x)))]
    if finals_only:
        t = t[~t["tag"].map(lambda x: bool(PRE.search(x)))]
    avail = (t.index + pd.Timedelta("1D")).floor("D")
    days = pd.date_range(avail.min().floor("D"), pd.Timestamp.now(tz="UTC").floor("D"), freq="D")
    daily = pd.Series(0.0, index=days)
    cnt = avail.value_counts()
    daily.loc[cnt.index] = cnt.to_numpy()
    n14 = daily.rolling(14).sum()
    base14 = daily.shift(14).rolling(365, min_periods=180).sum() / 365.0 * 14
    z = (n14 - base14) / np.sqrt(base14 + 1.0)
    return z.dropna().set_axis(z.dropna().index + pd.Timedelta("1D"))  # conocido al cierre del día


def run(finals_only, horizon):
    sig = {}
    for tok, repo in sources.GIT_REPOS.items():
        if tok in prices:
            sig[tok] = cadence_signal(sources.git_tag_dates(repo), finals_only)
    return panel_ic.panel_continuous(sig, prices, btc, horizon=horizon, expected_sign=1, n_perm=1000, min_names=5)


variants = [
    {"name": "all_14D", "primary": True, "description": "z de tasa de tags 14d vs 365d, fwd 14D", "result": run(False, "14D")},
    {"name": "all_7D", "description": "fwd 7D", "result": run(False, "7D")},
    {"name": "all_30D", "description": "fwd 30D", "result": run(False, "30D")},
    {"name": "finals_14D", "description": "solo tags finales, fwd 14D", "result": run(True, "14D")},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(
    ID, TITLE, variants=variants, tester="T5",
    data_sources=[{"name": f"GitHub {r} (tags, clon treeless)", "url": f"https://github.com/{r}", "range": "histórico completo"}
                  for r in list(sources.GIT_REPOS.values())[:3]] +
                 [{"name": "resto de repos oficiales (ver sources.GIT_REPOS)", "url": "https://github.com/", "range": "idem"},
                  {"name": "Binance spot 1d {TOKEN}USDT", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/", "range": "2018-..hoy"}],
    notes=("Los tags son una versión grosera de 'cadencia de releases pre-mainnet': mezclan parches de seguridad, rc y mainnet; "
           "no se identifican upgrades de mainnet individuales. 'ETH' usa go-ethereum (una sola implementación). SOL excluida: agave "
           "solo conserva tags desde 2024-03. GH Archive (BigQuery) para commits a ramas de release no se ejecutó: el panel de tags ya "
           "no es significativo/robusto y el costo de BigQuery (TB) excede lo razonable para un efecto sin señal. Ver ic_by_token. all_30D tuvo p=0.024 nominal (IC 0.062, OOS 0.052) pero es 1 de 4 variantes (p_adj=0.096): exploratorio, no EDGE."))
print(doc["verdict"], doc["verdict_reasons"])
