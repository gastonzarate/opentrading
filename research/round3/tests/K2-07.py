"""K2-07 — Snapshot Vote-Turnout Surprise.

Ficha: docs/research/round3/k2-timing-metadata.md §K2-07.
Diseño fijado ANTES de mirar resultados:
- Eventos: propuestas CERRADAS de 23 espacios de Snapshot (hub.snapshot.org/graphql) cuyo token cotiza en Binance spot USDT.
  t = `end` de la votación (el conteo final de votantes es público desde ese instante). AAVE/SNX devolvieron 0 propuestas con
  el space id usado: excluidos.
- Señal: z = (log(1+votes) - media de las 10 propuestas previas del espacio) / sd de esas 10 (>=8 previas). Causal.
- Retorno anormal 1d spot - BTC en [24h, 8d] desde `end` (entrada en el primer cierre diario >= 24 h después); muestra
  no solapada greedy por token.
- Primaria: IC (Spearman) z -> retorno, signo esperado +1 (la dirección de la propuesta no se clasifica: limitación),
  permutación dentro de token (2000), OOS 60/40, parcial por vol.
- Variantes: sin CAKE/CVX/BAL (espacios con propuestas casi diarias), ventana [24h,4d], |retorno| como target (vol), umbral P&L fijo 1.0.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from harness import verdict  # noqa: E402
from t5 import event_ic, sources  # noqa: E402

ID, TITLE = "K2-07", "Snapshot Vote-Turnout Surprise"
P = sources.snapshot_proposals()
P = P[P["votes"] > 0].copy()
P["lv"] = np.log1p(P["votes"])
P = P.sort_values(["token", "end"])
g = P.groupby("token")["lv"]
mu = g.transform(lambda x: x.shift(1).rolling(10, min_periods=8).mean())
sd = g.transform(lambda x: x.shift(1).rolling(10, min_periods=8).std())
P["z"] = (P["lv"] - mu) / sd.replace(0, np.nan)
P = P.dropna(subset=["z"]).rename(columns={"end": "t"})
toks = sorted(P["token"].unique())
got, err = sources.prefetch_klines([(f"{t}USDT", "1d", "spot", None, None) for t in toks] + [("BTCUSDT", "1d", "spot", None, None)])
btc = got.pop(("BTCUSDT", "spot"))
prices = {t: got[(f"{t}USDT", "spot")] for t in toks if (f"{t}USDT", "spot") in got}
ev = P[P["token"].isin(prices)]
print("eventos:", len(ev), ev.groupby("token").size().to_dict(), "sin precio:", [t for t in toks if t not in prices])
kw = dict(expected_sign=1, n_perm=2000)
light = ev[~ev["token"].isin(["CAKE", "CVX", "BAL"])]
variants = [
    {"name": "all_24h_8d", "primary": True, "description": "IC z -> ret [24h,8d]", "result": event_ic.event_ic(ev, prices, btc, "24h", "192h", **kw)},
    {"name": "light_24h_8d", "description": "sin CAKE/CVX/BAL", "result": event_ic.event_ic(light, prices, btc, "24h", "192h", **kw)},
    {"name": "all_24h_4d", "description": "[24h,4d]", "result": event_ic.event_ic(ev, prices, btc, "24h", "96h", **kw)},
    {"name": "all_abs_24h_8d", "description": "target |ret| (vol), sin signo", "result": event_ic.event_ic(ev, prices, btc, "24h", "192h", abs_ret=True, **kw)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(
    ID, TITLE, variants=variants, tester="T5",
    data_sources=[{"name": "Snapshot GraphQL (proposals cerradas)", "url": "https://hub.snapshot.org/graphql", "range": f"{ev['t'].min():%Y-%m-%d}..{ev['t'].max():%Y-%m-%d} ({len(ev)} propuestas)"},
                  {"name": "Binance spot 1d {TOKEN}USDT", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/", "range": "2020-..hoy"}],
    notes=("P&L bruto positivo (Sharpe 0.79, n=676) con IC nulo (p=0.30): no hay señal monotónica z->retorno; el P&L viene de las colas z>1/z<-1 y no es significativo por permutación. Sin clasificación de dirección de la propuesta (la ficha pide long/short según dirección): se asume +1. Snapshot voter count puede incluir "
           "votos de bots/sybil. Nota: api.snapshot.org (la URL de la ficha) no respondió; funciona hub.snapshot.org."))
print(doc["verdict"], doc["verdict_reasons"])
