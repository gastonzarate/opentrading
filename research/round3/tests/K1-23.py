"""K1-23 — Dispersión de IV entre activos (concentración de miedo), BTC vs ETH (DVOL).

Ficha: docs/research/round3/k1-derivados.md §K1-23.
Diseño fijado ANTES de mirar resultados:
- Universo: BTC y ETH (únicos DVOL públicos; SOL tiene opciones pero NO índice de vol histórico gratis).
  Con 2 activos la 'std cross-sectional' = |ln(IV_ETH/IV_BTC)|/sqrt(2): es una dispersión de 2 puntos, no una
  cross-section real (limitación declarada).
- Señal: z causal (ventana 90d, 2160 barras 1h) de la dispersión; se usa -z (baja dispersión = estrés sistémico).
  Índice = fin de barra del DVOL (cierre conocido).
- Objetivo: movimiento absoluto forward de la canasta 50/50 BTC-ETH (abs_proxy), horizontes 1D/3D/7D.
- Primaria: -disp_z vs |ret| fwd 3D, expected +1, IC parcial controlando por rv y por NIVEL de DVOL (separar de F5).
- Variantes: estrés = nivel_z - disp_z vs |ret| fwd 3D (+1); estrés vs retorno firmado de la canasta 3D (-1,
  defensivo) con regla short en estrés extremo (>1).
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from _t2util import abs_proxy  # noqa: E402

from harness import battery, verdict  # noqa: E402
from harness.data import binance, deribit  # noqa: E402

ID, TITLE = "K1-23", "Dispersión de IV entre activos (BTC/ETH DVOL)"
b = deribit.dvol("BTC", 3600)["close"]
e = deribit.dvol("ETH", 3600)["close"]
pb = binance.klines("BTCUSDT", "1h", "spot")["close"]
pe = binance.klines("ETHUSDT", "1h", "spot")["close"]
iv = pd.concat([b, e], axis=1, keys=["b", "e"]).dropna()
disp = (np.log(iv["e"] / iv["b"])).abs() / np.sqrt(2)
lvl = np.log(iv.mean(axis=1))
W = 2160
z = lambda s: (s - s.rolling(W).mean()) / s.rolling(W).std()  # noqa: E731
dz, lz = z(disp).dropna(), z(lvl).dropna()
r = pd.concat([np.log(pb).diff(), np.log(pe).diff()], axis=1, keys=["b", "e"]).dropna()
basket = np.exp((0.5 * r["b"] + 0.5 * r["e"]).cumsum())
ap = abs_proxy(basket)
common = dict(horizons=["1D", "3D", "7D"], primary="3D", n_perm=2000, vol_window=168)
stress = (lz - dz).dropna()
variants = [
    {"name": "lowdisp_abs", "primary": True, "description": "-disp_z vs |ret| fwd 3D (+1), control nivel DVOL",
     "result": battery.continuous(-dz, ap, expected_sign=1, controls={"dvol_level": lz}, **common)},
    {"name": "stress_abs", "description": "nivel_z - disp_z vs |ret| fwd 3D (+1)",
     "result": battery.continuous(stress, ap, expected_sign=1, **common)},
    {"name": "stress_ret", "description": "estrés vs retorno firmado canasta (-1), short si estrés>1, hold 3D",
     "result": battery.continuous(stress, basket, expected_sign=-1,
                                  rule=lambda s: np.where(s > 1, -1, 0), hold="3D", **common)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(
    ID, TITLE, variants=variants, tester="T2",
    data_sources=[
        {"name": "Deribit DVOL BTC y ETH 1h", "url": "https://www.deribit.com/api/v2/public/get_volatility_index_data",
         "range": f"{iv.index[0]:%Y-%m-%d}..{iv.index[-1]:%Y-%m-%d}"},
        {"name": "Binance spot BTCUSDT/ETHUSDT 1h", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/",
         "range": f"{r.index[0]:%Y-%m-%d}..{r.index[-1]:%Y-%m-%d}"}],
    notes="Cobertura: SOL quedó fuera por falta de índice de vol histórico; el test es solo BTC/ETH (limitación de cobertura, no DATA-GATED). Dispersión de 2 activos. Objetivo = movimiento absoluto fwd (abs_proxy); sin P&L en las dos primeras variantes. "
          f"Variante secundaria stress_abs: IC no solapado {variants[1]['result']['horizons']['3D']['ic_nonoverlap']:+.3f} (p={variants[1]['result']['horizons']['3D']['p_perm']:.3f}) pero IC parcial |rv {variants[1]['result']['horizons']['3D']['partial']['ic'] if isinstance(variants[1]['result']['horizons']['3D']['partial'], dict) else 'ver JSON'}: es el nivel de DVOL (vol persistente), no la dispersión.")
print(doc["verdict"], doc["verdict_reasons"])
