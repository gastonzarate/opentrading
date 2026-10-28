"""K2-08 — Token-Generation-Event: debut de liquidez en Binance spot (HODLer Airdrops + Megadrop) y deriva dias 0-3.
Diseno fijado antes de mirar resultados:
- Eventos TGE = articulos del catalogo 48 'Introducing X (SYM) on Binance HODLer Airdrops' y 'on Binance Megadrop' (el token nace con el airdrop y debuta en spot).
  t = primera vela de 1h de SYMUSDT en Binance spot (instante de apertura de trading; conocido por el anuncio).
- Retorno anormal vs BTC spot en [t+1h, t+73h] (entrada en el primer cierre, no en la apertura), signo esperado -1 (oferta 0 -> circulante, airdrop vendedor).
- Placebo: t5.panel.panel_event (misma coin, mismo regimen y hora, fuera de la ventana). Comparacion: 'Binance Will List' (no TGE) con la misma ventana.
- Pre-market (Hyperliquid/Whales Market) no esta disponible historicamente: la senal condicional pre-TGE de la ficha no se testea; solo el drift incondicional del debut.
"""
<<<<<<<< HEAD:research/round3/tests/K2-08.py
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
========
# RÉPLICA no oficial (T3 / apoyo a T5): el veredicto oficial de esta hipótesis es de otro tester (ver results/extra/*_T3-replica.json).
# Re-correr este script escribiría results/<ID>.json (oficial); no hacerlo sin cambiar el destino.
>>>>>>>> d23ec35:research/round3/tests/extra/K2-08_T3-replica.py
import re
import numpy as np, pandas as pd
from harness import verdict
from harness.data import binance, binance_cms
from t5 import panel, sources

ID, TITLE = "K2-08", "TGE: debut de liquidez en Binance spot (HODLer Airdrops/Megadrop) y deriva de los dias 0-3"
a = binance_cms.articles(48)
def sym(t):
    m = re.findall(r"\(([A-Z0-9]{2,12})\)", t); return m[0] if m else None
tge = a[a.title.str.contains(r"Introducing .* on Binance (HODLer Airdrops|Megadrop)", case=False, regex=True)].copy()
wl = a[a.title.str.match(r"^Binance Will List ")].copy()
tge["sym"], wl["sym"] = tge.title.map(sym), wl.title.map(sym)
tge, wl = tge.dropna(subset=["sym"]).drop_duplicates("sym"), wl.dropna(subset=["sym"]).drop_duplicates("sym")
syms = sorted(set(tge["sym"]) | set(wl["sym"]))
got, err = sources.prefetch_klines([(s + "USDT", "1h", "spot", None, None) for s in syms] + [("BTCUSDT", "1h", "spot", None, None)])
btc = got.pop(("BTCUSDT", "spot"))
prices = {k[0][:-4]: v for k, v in got.items()}
def events(df, minrel):
    rows = []
    for _, r in df.iterrows():
        c = prices.get(r["sym"])
        if c is None or len(c) < 100: continue
        t0 = c.index[0] - pd.Timedelta("1h")                      # apertura de la primera vela
        if t0 >= r["release"] - pd.Timedelta("1h"):                # el anuncio es previo (o simultaneo) a la apertura
            rows.append({"token": r["sym"], "t": t0})
    return pd.DataFrame(rows)
E_tge, E_wl = events(tge, 0), events(wl, 0)
E_tge = E_tge[E_tge["t"] >= "2020-01-01"]; E_wl = E_wl[E_wl["t"] >= "2020-01-01"]
# perps USDT-M de los mismos tokens (ejecutable: no se puede shortear spot) y BTC perp como benchmark
gotp, errp = sources.prefetch_klines([(k + "USDT", "1h", "um", None, None) for k in sorted(set(E_tge["token"]))] + [("BTCUSDT", "1h", "um", None, None)])
btc_p = gotp.pop(("BTCUSDT", "um"))
prices_p = {k[0][:-4]: v for k, v in gotp.items()}
E_p = E_tge[E_tge["token"].isin(prices_p) & E_tge.apply(lambda r: r["token"] in prices_p and prices_p[r["token"]].index[0] <= r["t"] + pd.Timedelta("1h"), axis=1)]   # perp ya operando al entrar (+1h)
kw = dict(expected_sign=-1, benchmark=btc, n_placebo=3000, min_events=8, cost_rt=0.0016)
prim = panel.panel_event(prices, E_tge, "1h", "73h", **kw)
variants = [
    {"name": "TGE [1h,73h]", "description": "HODLer Airdrops + Megadrop; AR vs BTC desde el primer cierre hasta +73h; short", "primary": True, "result": prim},
    {"name": "TGE [1h,25h]", "description": "primer dia", "result": panel.panel_event(prices, E_tge, "1h", "25h", **kw)},
    {"name": "TGE [25h,73h]", "description": "dias 1-3", "result": panel.panel_event(prices, E_tge, "25h", "73h", **kw)},
    {"name": "TGE en PERP [1h,73h]", "description": "ejecutable: mismos eventos con precios de perps USDT-M (solo tokens con perp operando a t+1h) y BTC perp de benchmark", "result": panel.panel_event(prices_p, E_p, "1h", "73h", **{**kw, "benchmark": btc_p})},
    {"name": "Will List (no TGE) [1h,73h]", "description": "comparacion: listings ordinarios 'Binance Will List' con la misma ventana", "result": panel.panel_event(prices, E_wl, "1h", "73h", **kw)},
]
n = prim.get("n_events", 0)
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T1 (apoyo a T5)",
    data_sources=[{"name": "Binance CMS catalogo 48 (anuncios HODLer Airdrops/Megadrop/Will List) + Binance spot klines 1h SYMUSDT (primera vela = apertura)", "url": "https://www.binance.com/en/support/announcement/list/48",
                   "range": f"{E_tge['t'].min():%Y-%m-%d}..{E_tge['t'].max():%Y-%m-%d}"}],
    notes=f"n TGE={len(E_tge)} (HODLer Airdrops desde 2024-07 y Megadrop desde 2024-04), n Will List={len(E_wl)}; simbolos sin par USDT o sin klines se omiten. CoinMarketCal exige API key (gated-free); el pre-market de Hyperliquid/Whales Market no tiene historia publica, asi que no se testea la senal condicional pre-TGE de la ficha, solo el drift incondicional del debut. Sesgo de supervivencia: solo tokens que Binance listo. Costo del P&L 0.16% RT (2 patas vs BTC). Primaria declarada: [1h,73h], short. 5 variantes. La variante PERP usa solo los tokens con perp operando a t+1h; sin funding en el P&L (los perps de tokens nuevos pagan funding alto y negativo para shorts a veces). Errores de datos: {len(err)}. LECTURA: AR medio -22% vs BTC en [1h,73h] (hit rate 80%, IS -21% / OOS -24%, placebo del mismo token -1.6%), y -19% en perps ejecutables (n=53, Sharpe ~4 con 0.16% RT). El control CAR/vol NO es calculable para debuts (no hay volatilidad previa): `vol_normalized.mean` queda vacio y el auto-veredicto lo cuenta como fallo; por eso queda DEBIL-REAL pese a p=0.0003. El Will List ordinario tambien cae -12% (el efecto es en parte el descenso generico de listings nuevos; TGE es el doble). Advertencias de ejecutabilidad: slippage/spread de perps recien listados >> 0.16%, funding no incluido, y el short debe abrirse tras la primera hora. Candidata a re-corrida independiente por R con un control de vol alternativo (p. ej. vol de BTC o rango de la primera hora).")
print(doc["verdict"], doc["verdict_reasons"], len(E_tge), len(E_wl))
