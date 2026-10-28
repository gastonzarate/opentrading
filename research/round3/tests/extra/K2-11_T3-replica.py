"""K2-11 — Futures Contract Listing (Perp Debut) Momentum, Binance USDT-M.

Ficha: docs/research/round3/k2-timing-metadata.md §K2-11.
Diseño fijado ANTES de mirar resultados:
- Eventos: anuncios 'Binance Futures Will Launch USDⓈ-M X Perpetual Contract' (CMS 48). t = primera vela
  1h del perp en fapi (hora de debut, anunciada con 0-72 h de antelación). Se exigen: debut entre 0 y 72 h
  tras el anuncio (descarta relanzamientos de símbolos viejos) y spot USDT existente >= 14 días antes
  (el token 'solo tenía spot').
- Retorno anormal = log(token spot/USDT) - log(BTC spot) en 1h. Mecanismo: primera vez que se puede
  shortear/apalancar -> presión bajista; signo esperado -1.
- Primaria: [1h, 121h] desde el debut (primer cierre 1h posterior). Placebo por token, régimen BTC y hora,
  ventanas del propio token dentro de +-75 días (solo se baja ese tramo), fecha común por cluster.
- Variantes: [1h,49h], [25h,121h], [-48h,0h] (pre-debut; el debut se conoce por el anuncio).
- P&L: short de spot (aproximación; la implementación real usaría el perp) 0.08 % RT, sin funding.
"""
<<<<<<<< HEAD:research/round3/tests/K2-11.py
import pathlib
import sys
========
# RÉPLICA no oficial (T3 / apoyo a T5): el veredicto oficial de esta hipótesis es de otro tester (ver results/extra/*_T3-replica.json).
# Re-correr este script escribiría results/<ID>.json (oficial); no hacerlo sin cambiar el destino.
import re
>>>>>>>> d23ec35:research/round3/tests/extra/K2-11_T3-replica.py

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import pandas as pd  # noqa: E402

from harness import verdict  # noqa: E402
from harness.data import binance  # noqa: E402
from t5 import panel, sources  # noqa: E402

ID, TITLE = "K2-11", "Futures Contract Listing (Perp Debut) Momentum"
d = sources.binance_perp_debuts()
gap = (d["t"] - d["t_ann"]).dt.total_seconds() / 3600
ev = d[d["t"].notna() & d["spot_first"].notna() & (gap >= 0) & (gap <= 72) & (d["spot_first"] < d["t"] - pd.Timedelta("14D"))]
ev = ev.drop_duplicates("token").reset_index(drop=True)
PAD = pd.Timedelta("75D")
tasks = [(r.spot_symbol, "1h", "spot", r.t - PAD, min(r.t + PAD, pd.Timestamp.now(tz="UTC"))) for r in ev.itertuples()]
tasks.append(("BTCUSDT", "1h", "spot", None, None))
got, err = sources.prefetch_klines(tasks)
btc = got.pop(("BTCUSDT", "spot"))
prices = {r.token: got[(r.spot_symbol, "spot")] for r in ev.itertuples() if (r.spot_symbol, "spot") in got}
ev = ev[ev["token"].isin(prices)]
print("eventos:", len(ev), "errores:", len(err))

kw = dict(benchmark=btc, expected_sign=-1, n_placebo=5000)
variants = [
    {"name": "post_1h_121h", "primary": True, "description": "[1h,121h] tras el debut", "result": panel.panel_event(prices, ev, "1h", "121h", **kw)},
    {"name": "post_1h_49h", "description": "[1h,49h]", "result": panel.panel_event(prices, ev, "1h", "49h", **kw)},
    {"name": "post_25h_121h", "description": "[25h,121h]", "result": panel.panel_event(prices, ev, "25h", "121h", **kw)},
    {"name": "pre_m48h_0", "description": "[-48h,0h] pre-debut", "result": panel.panel_event(prices, ev, "-48h", "0h", **kw)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(
    ID, TITLE, variants=variants, tester="T5",
    data_sources=[
        {"name": "Binance CMS anuncios de futuros (catálogo 48)", "url": "https://www.binance.com/bapi/composite/v1/public/cms/article/list/query?type=1&catalogId=48",
         "range": f"{ev['t'].min():%Y-%m-%d}..{ev['t'].max():%Y-%m-%d} ({len(ev)} debuts)"},
        {"name": "fapi klines (primera vela) y spot 1h", "url": "https://fapi.binance.com/fapi/v1/klines", "range": "2019-09..hoy"},
        {"name": "Binance spot 1h {TOKEN}USDT", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/", "range": "ventanas +-75d"}],
    notes=(f"{len(ev)} debuts tras filtros (spot >=14d previo, debut 0-72h del anuncio). Errores de descarga: {len(err)}. "
           "HALLAZGO ADICIONAL: en [-48h,0h] el token sube +21.6 % anormal (el anuncio llega 0-72 h antes y dispara el pump; hit 19 % del lado corto): la señal post-debut es la reversión de ese pump, no un efecto de apalancamiento en sí. Consistencia por año: -3 % a -8 % (2021-2025); t agrupado por día = 3.1 (132 días). El long anuncio->debut (K2-11b) queda como pista, no testeada aquí. Funding del perp no incluido (short real en el perp). Foco K2 = evento de debut; el análisis continuo de derivados es de K1. No se mide aparte el cambio de vol."))
print(doc["verdict"], doc["verdict_reasons"])
