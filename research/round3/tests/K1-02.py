import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
import t1lib
from harness import battery, verdict
from harness.data import binance, bybit

ID, TITLE = "K1-02", "Dispersión de funding entre venues del mismo activo (fragmentación)"
variants, srcs = [], []
for coin, prim in [("BTC", True), ("ETH", False), ("SOL", False)]:
    b = binance.funding_rate(coin + "USDT")
    y = bybit.funding(coin + "USDT", "linear", start="2022-01-01")
    h = t1lib.hl_funding_8h(coin)
    df = pd.concat({"bin": b, "byb": y, "hl": h}, axis=1).dropna()   # ts de settlement 8h comun
    df = df[df.index >= "2023-05-12"]
    disp = df.std(axis=1)
    lvl = df.mean(axis=1)
    z = (disp - disp.rolling(90).mean()) / disp.rolling(90).std()      # 90 settlements = 30 dias
    sig = z * np.sign(lvl)                                              # dispersion alta con funding medio >0 => crowding long
    px = binance.klines(coin + "USDT", "1h", "um")["close"]
    common = dict(close=px, horizons=["8h", "1D", "2D"], expected_sign=-1, funding=b, n_perm=2000, vol_window=24 * 30,
                  controls={"lvl": lvl})
    rule = lambda s: np.where(s > 1.5, -1, np.where(s < -1.5, 1, 0))
    variants.append({"name": f"{coin}-disp-signada-z30", "description": f"{coin}: z30d de std(funding) entre Binance/Bybit/HL x signo del nivel medio; control nivel",
                     "primary": prim, "result": battery.continuous(sig, primary="1D", rule=rule, hold="1D", **common)})
    if prim:
        variants.append({"name": "BTC-disp-sin-signo", "description": "z30d de dispersion sin signo (contrarian si nivel>0 no se usa)",
                         "result": battery.continuous(z, primary="1D", **common)})
    srcs.append({"name": f"{coin}: Binance fundingRate + Bybit v5 funding/history + Hyperliquid fundingHistory", "url": "https://api.hyperliquid.xyz/info",
                 "range": f"{df.index[0]:%Y-%m-%d}..{df.index[-1]:%Y-%m-%d}"})
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T1", data_sources=srcs[:1],
    notes="Venues: Binance, Bybit, Hyperliquid (hourly sumado a 8h). OKX no se incluye: funding-rate-history solo devuelve ~100 dias (verificado: 3 paginas de 100, oldest 2026-07-27); dYdX sin fuente verificada. Muestra desde 2023-05 (limite de HL). Primaria declarada: BTC, z30d de std signada por nivel, 1D, regla |z|>1.5 contrarian. 4 variantes (ETH/SOL robustez).")
print(doc["verdict"], doc["verdict_reasons"])
