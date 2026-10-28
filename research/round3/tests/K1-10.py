"""K1-10 — Put/Call ratio de VOLUMEN de opciones (Deribit) como sentimiento contrarian.

Ficha: docs/research/round3/k1-derivados.md §K1-10.
Datos: historial de trades de opciones de Deribit (history.deribit.com), volumen diario por tipo agregado desde los trades
(contratos = BTC/ETH nocional). 2019-03 -> hoy.
Diseño fijado ANTES de mirar resultados:
- Señal: ratio = vol_puts/vol_calls del día UTC t; se publica al cierre del día (índice = t+1d 00:00 UTC).
  z causal ventana 30d. Contrarian: ratio extremo alto (pánico) => retorno fwd POSITIVO (expected_sign=+1).
- Primaria: BTC, horizontes 1D/2D/3D (primaria 2D), IC parcial controlando rv y retorno de los 5 días previos.
  Regla: long si z>1, short si z<-1, hold 2D.
- Variantes: ratio ponderado por USD (nocional); ETH (vs ETHUSDT spot).
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from _t2opt import load_trades  # noqa: E402

from harness import battery, verdict  # noqa: E402
from harness.data import binance  # noqa: E402

ID, TITLE = "K1-10", "Put/Call ratio de volumen (Deribit) contrarian"
END = (pd.Timestamp.now(tz="UTC").normalize() - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
rule = lambda s: np.where(s > 1, 1, np.where(s < -1, -1, 0))  # noqa: E731


def pc_series(cur, start, weight):
    t = load_trades(cur, start, END)
    col = "usd" if weight == "usd" else "amount"
    d = t.assign(day=t.index.floor("D")).groupby(["day", "cp"])[col].sum().unstack("cp").fillna(0.0)
    d = d[(d["C"] > 0) & (d["P"] > 0)]
    r = np.log(d["P"] / d["C"])
    r.index = r.index + pd.Timedelta(days=1)  # conocido al cierre del día
    z = (r - r.rolling(30).mean()) / r.rolling(30).std()
    return z.dropna(), d


def run(cur, start, weight, name, primary=False):
    z, d = pc_series(cur, start, weight)
    px = binance.klines(cur + "USDT", "1h", "spot", start=start)["close"]
    ret5 = np.log(px.resample("1D").last()).diff(5)
    ret5.index = ret5.index + pd.Timedelta(days=1)
    v = {"name": name, "description": f"{cur} log(P/C) {weight} z30d", "result": battery.continuous(
        z, px, horizons=["1D", "2D", "3D"], primary="2D", expected_sign=1, controls={"ret5d": ret5.dropna()},
        rule=rule, hold="2D", max_age="2D", n_perm=2000, vol_window=168)}
    if primary:
        v["primary"] = True
    return v, d, px


v1, d, px = run("BTC", "2019-03-30", "amount", "BTC_vol", True)
variants = [v1, run("BTC", "2019-03-30", "usd", "BTC_usd")[0], run("ETH", "2020-03-20", "amount", "ETH_vol")[0]]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(
    ID, TITLE, variants=variants, tester="T2",
    data_sources=[
        {"name": "Deribit history API get_last_trades_by_currency_and_time (kind=option)", "url": "https://history.deribit.com/api/v2/public/get_last_trades_by_currency_and_time",
         "range": f"{d.index[0]:%Y-%m-%d}..{d.index[-1]:%Y-%m-%d}, {len(d)} días BTC"},
        {"name": "Binance spot klines 1h", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/", "range": f"{px.index[0]:%Y-%m-%d}.."}],
    notes="Volumen put/call agregado de los trades públicos (incluye bloques). 3 variantes.")
print(doc["verdict"], doc["verdict_reasons"])
