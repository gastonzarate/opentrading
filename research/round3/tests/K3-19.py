"""K3-19 — Rebalanceo de índices/fondos cripto con altas y bajas (Grayscale GDLC/DEFG/GSC/AI, replicando índices CoinDesk).

REABIERTA tras la objeción de R/TL: la fuente gratuita existe (comunicados de GlobeNewswire y espejos). Hallazgo central:
los comunicados son POSTERIORES a la ejecución ('Grayscale has adjusted ... by selling/purchasing', ponderaciones al cierre
del día previo), así que la ventana [anuncio, ejecución] de la ficha NO es operable: solo el post-anuncio.

Diseño fijado ANTES de mirar resultados:
- Eventos: 38 altas/bajas en 15 comunicados (harness/data/index_events.py). available_at = publicación del comunicado.
  Entrada en el primer cierre diario >= available_at. Retorno RELATIVO token/BTC (controla el mercado); altas +1, bajas −1
  (long entrantes / short salientes), de modo que CAR>0 = el signo de la ficha.
- Primaria: fade post-anuncio, ventana [0,+7d], expected_sign = −1 (la ficha pide 'fade post-ejecución'; la presión de compra
  ya se ejecutó). Variantes: (2) [0,+3d] fade; (3) DIAGNÓSTICO ex post no operable: [−3d,0] expected +1 (¿se adelantó el
  precio al flujo?); (4) solo altas [0,+7d]; (5) solo bajas [0,+7d].
- Placebo: entradas aleatorias del mismo token (mismo régimen BTC, ventana sin eventos), 5000 réplicas. P&L: par token/BTC,
  2 patas × 0.08 % (regla TL de costo por pata).
- Universo: se reporta cuántos eventos quedan fuera por falta de par USDT de Binance con historia (ilíquidos/sin par) y se
  declara sesgo de supervivencia (los tokens listados hoy en Binance).
- Comparaciones múltiples: 5 variantes.
"""
import _t3 as t
import numpy as np
import pandas as pd
from harness.data import binance, index_events

SUPPORT = None
ID, TITLE = "K3-19", "Index Rebalance Front-Running (Grayscale GDLC/DEFG/GSC/AI)"
ev = index_events.grayscale()
bench = t.btc("1d")
SYM = {"MATIC": ["MATICUSDT", "POLUSDT"], "RENDER": ["RENDERUSDT", "RNDRUSDT"]}
px, no_pair = {}, []
for k in sorted(ev["key"].unique()):
    ser = None
    for sym in SYM.get(k, [f"{k}USDT"]):
        try:
            ser = binance.klines(sym, "1d", "spot")["close"]
            break
        except Exception:  # noqa: BLE001
            continue
    if ser is None or len(ser) < 300:
        no_pair.append(k)
    else:
        px[k] = ser
ev_ok = ev[ev["key"].isin(px)].copy()
dropped = ev[~ev["key"].isin(px)]
adds, rems = ev_ok[ev_ok["sign"] > 0], ev_ok[ev_ok["sign"] < 0]
V = [
    ("fade_0_7d", True, "signed [0,+7d], fade (−1)", dict(events=ev_ok, h_days=7, expected_sign=-1)),
    ("fade_0_3d", False, "signed [0,+3d], fade (−1)", dict(events=ev_ok, h_days=3, expected_sign=-1)),
    ("diag_pre_m3_0", False, "DIAGNÓSTICO ex post [−3d,0] (+1) no operable", dict(events=ev_ok, h_days=3, expected_sign=1, start_days=-3)),
    ("adds_0_7d", False, "solo altas [0,+7d], CAR relativo (fade −1)", dict(events=adds, h_days=7, expected_sign=-1)),
    ("removals_0_7d", False, "solo bajas [0,+7d] (signo por baja, fade −1)", dict(events=rems, h_days=7, expected_sign=-1)),
]
variants = []
for i, (name, prim, desc, kw) in enumerate(V):
    variants.append({"name": name, "primary": prim, "description": desc,
                     "result": t.pooled_event(kw.pop("events"), px, bench, kw.pop("h_days"), seed=i + 1, **kw)})
n_ok, n_all = len(ev_ok), len(ev)
doc = t.finalize(ID, TITLE, variants, [
    {"name": "Comunicados de rebalanceo de Grayscale (GlobeNewswire y espejos Yahoo/Nasdaq/AdvFN/Barchart/Finviz)", "url": "https://www.globenewswire.com/search/keyword/Grayscale%20Rebalancing", "range": f"{ev['avail'].min():%Y-%m-%d}..{ev['avail'].max():%Y-%m-%d} (15 comunicados, {n_all} altas/bajas)"},
    t.src(t.SRC_BINANCE, bench)],
    notes=(f"{n_ok}/{n_all} altas/bajas usables ({len(adds)} altas, {len(rems)} bajas); sin par USDT/historia en Binance (excluidos): {sorted(no_pair)} ({len(dropped)} eventos). "
           "Los comunicados son posteriores a la ejecución: la ventana pre-ejecución de la ficha no es operable (solo post-anuncio). "
           "Sesgo de supervivencia: universo = tokens con par spot en Binance hoy. Comunicados faltantes por no encontrarse en la búsqueda: 2022-10, 2023-01, 2023-04, 2025-04, 2026-01 (sin altas/bajas visibles). "
           "CoinDesk Indices/Hashdex NCI: sin histórico de anuncios accesible (solo 2026: 30-ene BNB+ / POL, SUI, ADA−; abr TAO+; jul LTC por AVAX; NCI HYPE+ efectivo 2026-09-01) -> n insuficiente, forward-collect."),
    tester="T3")
