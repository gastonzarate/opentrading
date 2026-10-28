"""K1-16 — Spread de funding DEX (Hyperliquid) vs CEX (Binance).

Ficha: docs/research/round3/k1-derivados.md §K1-16.
Diseño fijado ANTES de mirar resultados:
- HL funding (horario, tasa por hora) x8 -> equivalente 8h; Binance USDT-M funding (8h). Spread = HL8h - BIN8h.
  Cada observación se estampa en su fundingTime; en t se usa el último conocido de cada venue (asof).
- Señal: z causal del spread (ventana 30d = 720 barras 1h), 2023-05 -> hoy (limitado por HL).
- Primaria: BTC. spread_z alto => DEX más 'long-crowded' que CEX => retorno fwd NEGATIVO del activo
  (expected_sign=-1), horizontes 8h/1D/2D (primaria 1D). Regla: short si z>1, long si z<-1, hold 1D.
- Variantes: ETH, SOL (misma regla) y 'convergencia' BTC: la señal predice el cambio fwd del propio spread
  (-1), sirviendo la pregunta de la ficha: ¿predice retorno o solo convergencia?
- GMX no se incluye: su funding por segundo es otro mecanismo (funding de OI-skew), se deja fuera para
  no mezclar escalas; declarado.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from harness import battery, verdict  # noqa: E402
from harness.data import binance, hyperliquid  # noqa: E402

ID, TITLE = "K1-16", "Spread de funding DEX (Hyperliquid) vs CEX (Binance)"
H = ["8h", "1D", "2D"]


def build(coin):
    sym = coin + "USDT"
    px = binance.klines(sym, "1h", "um", start="2023-04-01")["close"]
    bf = binance.funding_rate(sym, "um")
    hf = hyperliquid.funding(coin)["funding_rate"] * 8
    bars = px.index
    b = bf.reindex(bars.union(bf.index)).ffill().reindex(bars)
    h = hf.reindex(bars.union(hf.index)).ffill().reindex(bars)
    sp = (h - b).dropna()
    z = (sp - sp.rolling(720).mean()) / sp.rolling(720).std()
    return px, bf, sp, z.dropna()


rule = lambda s: np.where(s > 1, -1, np.where(s < -1, 1, 0))  # noqa: E731
variants, srcs = [], {}
for coin, prim in [("BTC", True), ("ETH", False), ("SOL", False)]:
    px, bf, sp, z = build(coin)
    srcs[coin] = (px, sp)
    v = {"name": f"{coin}_ret", "description": f"{coin}: spread_z vs retorno fwd, short si z>1",
         "result": battery.continuous(z, px, horizons=H, primary="1D", expected_sign=-1, rule=rule, hold="1D",
                                      funding=bf, n_perm=2000, vol_window=168)}
    if prim:
        v["primary"] = True
    variants.append(v)
px, sp = srcs["BTC"]
conv = np.exp(sp * 100)  # log-retorno de 'conv' = cambio del spread (x100)
zb = build("BTC")[3]
variants.append({"name": "BTC_convergence", "description": "z del spread vs cambio fwd del propio spread (-1)",
                 "result": battery.continuous(zb, conv, horizons=H, primary="1D", expected_sign=-1, n_perm=2000, vol_window=168)})
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
conv_s = verdict.summarize(variants[-1]["result"])
doc = verdict.write_result(
    ID, TITLE, variants=variants, tester="T2",
    data_sources=[
        {"name": "Hyperliquid fundingHistory (info API)", "url": "https://api.hyperliquid.xyz/info", "range": "2023-05-12.."},
        {"name": "Binance USDT-M fundingRate", "url": "https://data.binance.vision/?prefix=data/futures/um/monthly/fundingRate/",
         "range": "2023-04.."},
        {"name": "Binance USDT-M klines 1h", "url": "https://data.binance.vision/?prefix=data/futures/um/monthly/klines/",
         "range": f"{px.index[0]:%Y-%m-%d}..{px.index[-1]:%Y-%m-%d}"}],
    notes=(f"Convergencia del spread (BTC, 1D): IC no solapado {conv_s['ic_nonoverlap']}, p={conv_s['p_perm']} "
           "(lookahead_suspicious=True ES ESPERADO: la señal es un z del propio spread y el objetivo su cambio, reversión mecánica sin fuga; operar la convergencia requiere capital en ambos venues, no testeado). "
           "(mean-reversion mecánica de un z-score persistente; no prueba la hipótesis de lag estructural). "
           "GMX excluido (ver docstring). 4 variantes; la primaria BTC se fijó antes de ver resultados."))
print(doc["verdict"], doc["verdict_reasons"])
