"""K1-07 — Pendiente de la term-structure de vol implícita (IV 7d / IV 30d) de Deribit.

Ficha: docs/research/round3/k1-derivados.md §K1-07.
Datos: IV por trade (iv del mark al momento del trade) del historial público de Deribit. No hay serie histórica de IV
ATM por vencimiento en la API pública; se reconstruye: mediana diaria de la IV de trades con |ln(K/F)|<10 % en dos buckets
de vencimiento: corto 3-10 d, largo 24-45 d (min 5 trades c/u). Es un proxy ruidoso (mezcla de moneyness y de hora).
Diseño fijado ANTES de mirar resultados:
- Señal: log(IV_corto/IV_largo) del día UTC t, publicada al cierre (índice t+1d); z causal 60d.
- Primaria: BTC, backwardation extrema => régimen de estrés => MOVIMIENTO ABSOLUTO fwd mayor (expected_sign=+1),
  horizontes 1D/3D/7D (primaria 3D), IC parcial controlando rv y nivel de DVOL (separar del nivel, ficha).
- Variantes: misma señal vs retorno firmado de BTC (defensivo, expected -1, short si z>1 hold 3D); ETH vs |ret| ETH.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from _t2opt import load_trades  # noqa: E402
from _t2util import abs_proxy  # noqa: E402

from harness import battery, verdict  # noqa: E402
from harness.data import binance, deribit  # noqa: E402

ID, TITLE = "K1-07", "Pendiente de la term-structure de IV (7d/30d)"
END = (pd.Timestamp.now(tz="UTC").normalize() - pd.Timedelta(days=1)).strftime("%Y-%m-%d")


def term_slope(cur, start):
    t = load_trades(cur, start, END)
    t = t[(t["iv"] > 0) & (t["mny"].abs() < 0.10)]
    t = t.assign(day=t.index.floor("D"))
    s = t[(t.dte >= 3) & (t.dte <= 10)].groupby("day")["iv"].agg(["median", "count"])
    lg = t[(t.dte >= 24) & (t.dte <= 45)].groupby("day")["iv"].agg(["median", "count"])
    d = s.join(lg, lsuffix="_s", rsuffix="_l", how="inner")
    d = d[(d["count_s"] >= 5) & (d["count_l"] >= 5)]
    r = np.log(d["median_s"] / d["median_l"])
    r.index = r.index + pd.Timedelta(days=1)
    z = (r - r.rolling(60).mean()) / r.rolling(60).std()
    return z.dropna(), d


zb, d = term_slope("BTC", "2019-03-30")
ze, _ = term_slope("ETH", "2020-03-20")
pb = binance.klines("BTCUSDT", "1h", "spot", start="2019-03-01")["close"]
pe = binance.klines("ETHUSDT", "1h", "spot", start="2020-03-01")["close"]
lvl = np.log(deribit.dvol("BTC", 3600)["close"].resample("1D").last().dropna())
lvl_z = ((lvl - lvl.rolling(90).mean()) / lvl.rolling(90).std()).dropna()
lvl_z.index = lvl_z.index + pd.Timedelta(days=1)
common = dict(horizons=["1D", "3D", "7D"], primary="3D", max_age="2D", n_perm=2000, vol_window=168)
variants = [
    {"name": "BTC_abs", "primary": True, "description": "BTC slope z60 vs |ret| fwd 3D (+1), control nivel DVOL",
     "result": battery.continuous(zb, abs_proxy(pb), expected_sign=1, controls={"dvol_level": lvl_z}, **common)},
    {"name": "BTC_ret", "description": "BTC slope z60 vs retorno firmado (-1), short si z>1 hold 3D",
     "result": battery.continuous(zb, pb, expected_sign=-1, rule=lambda s: np.where(s > 1, -1, 0), hold="3D", **common)},
    {"name": "ETH_abs", "description": "ETH slope z60 vs |ret| ETH fwd 3D (+1)",
     "result": battery.continuous(ze, abs_proxy(pe), expected_sign=1, **common)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(
    ID, TITLE, variants=variants, tester="T2",
    data_sources=[
        {"name": "Deribit history API trades de opciones (iv, index_price)",
         "url": "https://history.deribit.com/api/v2/public/get_last_trades_by_currency_and_time",
         "range": f"{d.index[0]:%Y-%m-%d}..{d.index[-1]:%Y-%m-%d}, {len(d)} días válidos BTC"},
        {"name": "Deribit DVOL", "url": "https://www.deribit.com/api/v2/public/get_volatility_index_data", "range": "2021-03.."},
        {"name": "Binance spot klines 1h", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/", "range": "2019-03.."}],
    notes=("IV de trades como proxy de la superficie (sin snapshots diarios de mark IV). Sin P&L en la primaria: categoría 'feature de vol para sizing' "
           "(sizing de riesgo en el bot), no trade direccional; contra retorno firmado es null. "
           "Control HAR+DVOL (auditoría independiente de R, review/K1-07_rerun.py, e446e1d; el 'rv' del harness sobre abs_proxy es el desvío del |r| a 7d, no el nivel): "
           "controlando por movimiento absoluto pasado a 1D/7D/30D más nivel de DVOL, IC parcial vs sum|r| fwd 3D (n=497 por fase, 3 fases): "
           "fase0 0.253, fase1 0.235, fase2 0.272 (p<0.001 en todas); IC bruto 0.308/0.354/0.304; OOS 0.41/0.44/0.35; OOS parcial 0.39/0.36/0.27. "
           "El movimiento de 7D por sí solo da IC 0.70 (clustering de vol) y la pendiente agrega ~0.25 de IC parcial."))
print(doc["verdict"], doc["verdict_reasons"])
