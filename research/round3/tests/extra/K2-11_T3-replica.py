"""K2-11 — Debut de un perp de Binance Futures sobre un token que ya cotizaba en spot.

Fuentes: anuncios oficiales 'Binance Futures Will Launch …' (CMS público, 573 artículos con releaseDate = available_at del
anuncio) y la primera vela diaria del perp USDT-M (data.binance.vision / fapi) para el día de debut. Se cruza con el spot
USDT del mismo token (debe existir ≥30 días antes del debut: 'antes solo tenía spot').

Diseño fijado ANTES de mirar resultados:
- Evento: token con spot USDT ≥30d antes del debut del perp. avail_anuncio = releaseDate del anuncio; avail_debut = cierre del
  primer día de negociación del perp (conocido al final de ese día).
- Primaria (post-debut, operable): CAR relativo spot token/BTC en [debut, +5d], expected_sign = −1 (shorts recién posibles).
- Variantes: (2) pre-anuncio→debut: [anuncio, +1d] (+1: 'anticipación'); (3) vol relativa del token [debut, +5d] (+1,
  reloj de movimiento absoluto token − BTC); (4) [debut, +10d].
- Placebo: ventanas aleatorias del mismo token (mismo régimen BTC, sin tocar eventos), 5000 réplicas. Costo 2 patas.
- Sesgo de supervivencia: solo perps con klines accesibles; los anuncios incluyen perps hoy deslistados (se usan si hay datos).
  Tokens elegidos por anuncios históricos, no por liquidez actual (point-in-time por construcción).
"""
# RÉPLICA no oficial (T3 / apoyo a T5): el veredicto oficial de esta hipótesis es de otro tester (ver results/extra/*_T3-replica.json).
# Re-correr este script escribiría results/<ID>.json (oficial); no hacerlo sin cambiar el destino.
import re

import _t3 as t
import numpy as np
import pandas as pd
from harness.data import binance, binance_cms
from harness.http import NotFound

SUPPORT = "T3 (apoyo a T5)"
ID, TITLE = "K2-11", "Futures Contract Listing (Perp Debut) Momentum"
cms = binance_cms.articles(48)
cms = cms[cms["title"].str.contains("Futures Will Launch", case=False) & ~cms["title"].str.contains("Multiple|TradFi|BTC-Margined|Coin-Margined|COIN-M", case=False)]


def tokens(title):
    m = re.search(r"Launch\s+(?:USD[ⓈS]?-?M(?:argined)?\s+|USDT-Margined\s+|USD[ⓈS]-Margined\s+)?(.+?)\s+(?:USD[ⓈT]?-?M(?:argined)?\s+)?(?:USDT\s+)?(?:Perpetual|Linear)", title)
    if not m:
        return []
    txt = m.group(1)
    toks = re.findall(r"\b([A-Z0-9]{2,12})(?:/?USDT)?\b", txt)
    return [x for x in toks if x not in ("AND", "USDT", "USD", "THE", "MARGINED")]


rows = []
for _, r in cms.iterrows():
    for tk in tokens(r["title"]):
        rows.append({"token": tk, "announce": r["release"]})
ev = pd.DataFrame(rows).drop_duplicates("token")
bench = t.btc("1d")
px, clk, info, drop = {}, {}, [], []
for _, r in ev.iterrows():
    tk = r["token"]
    try:
        debut = binance.first_kline_time(f"{tk}USDT", "um", "1d") + pd.Timedelta("1D")  # fin de la primera vela diaria del perp
        spot = binance.klines(f"{tk}USDT", "1d", "spot")["close"]
    except Exception as e:  # noqa: BLE001
        drop.append((tk, "sin klines")); continue
    if len(spot) < 330:
        drop.append((tk, "sin datos")); continue
    if spot.index[0] > debut - pd.Timedelta("30D"):
        drop.append((tk, "spot < 30d antes")); continue
    px[tk] = spot
    clk[tk] = t.absmove_clock(spot)
    info.append({"key": tk, "announce": r["announce"], "debut": debut})
info = pd.DataFrame(info)
ev_post = info.rename(columns={"debut": "avail"})[["key", "avail"]]
ev_pre = info.rename(columns={"announce": "avail"})[["key", "avail"]]
bclk = t.absmove_clock(bench)
variants = [
    {"name": "post_0_5d", "primary": True, "description": "token/BTC [debut,+5d] (−1)", "result": t.pooled_event(ev_post, px, bench, 5, -1, seed=1)},
    {"name": "post_0_10d", "description": "[debut,+10d] (−1)", "result": t.pooled_event(ev_post, px, bench, 10, -1, seed=2)},
    {"name": "announce_to_1d", "description": "[anuncio,+1d] (+1)", "result": t.pooled_event(ev_pre, px, bench, 1, 1, seed=3)},
    {"name": "vol_pre_5d_diag", "description": "DIAGNÓSTICO vol relativa [−5d,0] antes del debut (+1): si ya está alta, el efecto vol es selección de tokens calientes", "result": t.pooled_event(ev_post, clk, bclk, 5, 1, seed=5, start_days=-5)},
    {"name": "vol_0_5d", "description": "vol relativa [debut,+5d] (+1)", "result": t.pooled_event(ev_post, clk, bclk, 5, 1, seed=4)},
]
t.finalize(ID, TITLE, variants, [
    {"name": "Binance CMS: anuncios 'Futures Will Launch'", "url": "https://www.binance.com/bapi/composite/v1/public/cms/article/list/query?type=1&catalogId=48", "range": f"{cms['release'].min():%Y-%m-%d}..{cms['release'].max():%Y-%m-%d} ({len(cms)} anuncios)"},
    t.src({"name": "Binance USDT-M klines (debut del perp) y spot", "url": "https://data.binance.vision/?prefix=data/futures/um/monthly/klines/"}, bench)],
    notes=(f"{len(info)} tokens usables de {len(ev)} extraídos de los títulos ({len(drop)} descartados: {pd.Series([d[1] for d in drop]).value_counts().to_dict()}). Debut = primer cierre diario del perp (resolución diaria: el anuncio precede al debut por horas). "
           "Costo 2 patas (token/BTC). Perps TradFi/COIN-M excluidos. SUPERVIVENCIA: los perps deslistados no tienen klines por REST (310 de 389 descartes 'sin klines', entre ellos deslistados y títulos no parseables): la muestra son perps aún listados. Los eventos suelen ocurrir tras un pico de atención del token: la variante de vol post-debut debe leerse junto al diagnóstico previo [−5d,0]."),
    tester=SUPPORT)
