"""K2-24 — Scheduled Token Burn Countdown (BNB quarterly burn).

Ficha: docs/research/round3/k2-timing-metadata.md §K2-24.
Diseño fijado ANTES de mirar resultados:
- Eventos: anuncios 'Binance Completes the Nth Quarterly BNB Burn' (CMS catálogo 49, 2019-01..2023-10; el CMS no
  trae las quemas posteriores a 2023-10 y la fuente alternativa de la ficha exige API key de BscScan: no usada).
  t = releaseDate del anuncio. La quema es trimestral (mediados de ene/abr/jul/oct), así que la fecha es anticipable
  con ~+-4 días de error; entrar a t-5d usa el calendario aproximado, no la fecha exacta (se declara).
- Retorno anormal de BNBUSDT spot 1h menos BTCUSDT.
- Primaria: [-5d, 0h] signo +1 (buy the rumor). Variantes: [-10d,0h]; post [1h,5d] +1; post [1h,5d] -1.
  El resto de burns (cualquier token) NO se testea: sin feed único verificable de fechas.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import pandas as pd  # noqa: E402

from harness import verdict  # noqa: E402
from t5 import panel, sources  # noqa: E402

ID, TITLE = "K2-24", "Scheduled Token Burn Countdown (BNB quarterly)"
ann = sources.binance_announcements(49)
b = ann[ann["title"].str.contains(r"Quarterly BNB Burn", case=False) & ~ann["title"].str.contains("Update to")]
ev = pd.DataFrame({"token": "BNB", "t": b.index})
got, err = sources.prefetch_klines([("BNBUSDT", "1h", "spot", None, None), ("BTCUSDT", "1h", "spot", None, None)])
bnb, btc = got[("BNBUSDT", "spot")], got[("BTCUSDT", "spot")]
ev = ev[ev["t"] > bnb.index[0] + pd.Timedelta("12D")]
print("eventos:", len(ev), ev["t"].min(), ev["t"].max())
kw = dict(benchmark=btc, n_placebo=5000, min_events=8)
P = {"BNB": bnb}
variants = [
    {"name": "pre5d", "primary": True, "description": "[-5d,0h] +1", "result": panel.panel_event(P, ev, "-120h", "0h", expected_sign=1, **kw)},
    {"name": "pre10d", "description": "[-10d,0h] +1", "result": panel.panel_event(P, ev, "-240h", "0h", expected_sign=1, **kw)},
    {"name": "post5d_pos", "description": "[1h,5d] +1", "result": panel.panel_event(P, ev, "1h", "120h", expected_sign=1, **kw)},
    {"name": "post5d_neg", "description": "[1h,5d] -1 (sell the news)", "result": panel.panel_event(P, ev, "1h", "120h", expected_sign=-1, **kw)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(
    ID, TITLE, variants=variants, tester="T5",
    data_sources=[
        {"name": "Binance CMS 'Quarterly BNB Burn' (catálogo 49)", "url": "https://www.binance.com/bapi/composite/v1/public/cms/article/list/query?type=1&catalogId=49",
         "range": f"{ev['t'].min():%Y-%m-%d}..{ev['t'].max():%Y-%m-%d} ({len(ev)} quemas)"},
        {"name": "Binance spot 1h BNBUSDT/BTCUSDT", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/", "range": "2017-11..hoy"}],
    notes=("Solo BNB (un token) y N~%d: potencia baja. Quemas 2024-2026 no disponibles en el CMS (auto-burn publicado en bnbchain.org/BscScan; "
           "BscScan requiere API key). 'No se testearon' otros tokens con burn programado (OKB, CRO...) por falta de feed fechado." % len(ev)))
print(doc["verdict"], doc["verdict_reasons"])
