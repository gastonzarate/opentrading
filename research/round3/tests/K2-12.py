"""K2-12 — Index-Rebalance Anticipation (CoinDesk/CMC/CF indices) — misma base de eventos que K3-19.

REABIERTA (antes DATA-GATED). Los índices CoinDesk replicados por Grayscale (CoinDesk 5 -> GDLC, DeFi Select -> DEFG, Smart Contract
Platform Select -> GSC, AI) generan los eventos con altas/bajas (harness/data/index_events.py; ver K3-19). No son independientes de
K3-19 (mismas 34 altas/bajas usables): K2-12 testea el enunciado de la ficha ('long entrantes / short salientes ANTES del rebalance,
CAR [anuncio, rebalance]'); K3-19 testea el fade post-anuncio.

Hallazgo: la ventana [anuncio, ejecución] de la ficha no existe para estos fondos (los comunicados llegan DESPUÉS de la ejecución).
El enunciado se testea entonces como diagnóstico ex post no operable: ¿hubo anticipación en el precio ANTES del comunicado?

Diseño fijado ANTES de mirar resultados:
- Primaria: CAR relativo token/BTC firmado (altas +1, bajas −1) en [−3d, 0] respecto del primer cierre >= comunicado,
  expected_sign=+1. Variantes: [−7d,0] y [−1d,0]. Placebo mismo token/régimen/ventana sin eventos (5000). Costo por 2 patas.
- No operable: la entrada cae antes de que el evento sea público; si resultara significativo se registraría como
  'efecto de anticipación no tradeable', no como EDGE.
"""
import _t3 as t
import pandas as pd
from harness.data import binance, index_events

SUPPORT = "T3"
ID, TITLE = "K2-12", "Index-Rebalance Anticipation (CoinDesk/CMC indices; Grayscale replicantes)"
ev = index_events.grayscale()
bench = t.btc("1d")
SYM = {"MATIC": ["MATICUSDT", "POLUSDT"], "RENDER": ["RENDERUSDT", "RNDRUSDT"]}
px, no_pair = {}, []
for k in sorted(ev["key"].unique()):
    ser = None
    for sym in SYM.get(k, [f"{k}USDT"]):
        try:
            ser = binance.klines(sym, "1d", "spot")["close"]; break
        except Exception:  # noqa: BLE001
            continue
    (px.__setitem__(k, ser) if ser is not None and len(ser) >= 300 else no_pair.append(k))
ev_ok = ev[ev["key"].isin(px)]
variants = [
    {"name": "pre_m3_0", "primary": True, "description": "[−3d,0] firmado, ex post no operable", "result": t.pooled_event(ev_ok, px, bench, 3, 1, start_days=-3, seed=1)},
    {"name": "pre_m7_0", "description": "[−7d,0]", "result": t.pooled_event(ev_ok, px, bench, 7, 1, start_days=-7, seed=2)},
    {"name": "pre_m1_0", "description": "[−1d,0]", "result": t.pooled_event(ev_ok, px, bench, 1, 1, start_days=-1, seed=3)},
]
t.finalize(ID, TITLE, variants, [
    {"name": "Comunicados de rebalanceo de Grayscale (GlobeNewswire y espejos)", "url": "https://www.globenewswire.com/search/keyword/Grayscale%20Rebalancing", "range": f"{ev['avail'].min():%Y-%m-%d}..{ev['avail'].max():%Y-%m-%d}"},
    {"name": "CoinDesk Indices (anuncios de reconstitución) — sin histórico accesible", "url": "https://indices.coindesk.com/insights-and-announcements", "range": "solo 2026 vía WisdomTree/prensa"},
    t.src(t.SRC_BINANCE, bench)],
    notes=(f"Misma base de eventos que K3-19 ({len(ev_ok)}/{len(ev)} usables; sin par/historia: {sorted(no_pair)}). Enunciado de la ficha no operable (anuncio posterior a la ejecución). "
           "Eventos no independientes de K3-19. CoinDesk 20 / Hashdex NCI / CMC / CF: sin histórico de anuncios con fecha (forward-collect); licencia CoinDesk Indices/CF Benchmarks sin precio público."),
    tester="T3")
