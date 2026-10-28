import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import time
import numpy as np, pandas as pd, requests
import t1lib
from harness import battery, verdict
from harness.cache import cached_frame
from harness.data import binance

ID, TITLE = "K2-04", "Incidentes en status pages (Coinbase) y desvío de precio del venue vs índice (Binance)"
inc = t1lib.statuspage_incidents("status.coinbase.com")
t0, t1 = inc["created_at"].min().floor("D"), pd.Timestamp.now(tz="UTC").floor("D")


def cb_candles():
    def fetch():
        rows, cur = [], t0
        while cur < t1:
            end = min(cur + pd.Timedelta(hours=24), t1)
            for _ in range(5):
                r = requests.get("https://api.exchange.coinbase.com/products/BTC-USD/candles", params={"granularity": 300, "start": cur.isoformat(), "end": end.isoformat()}, timeout=30)
                if r.status_code == 200: break
                time.sleep(2)
            rows += r.json(); cur = end; time.sleep(0.2)
        df = pd.DataFrame(rows, columns=["t", "low", "high", "open", "close", "volume"]).drop_duplicates("t").sort_values("t")
        idx = pd.DatetimeIndex(pd.to_datetime(df["t"], unit="s", utc=True)).as_unit("ns") + pd.Timedelta("5min")      # fin de vela
        return pd.DataFrame({"close": df["close"].astype(float).values}, index=idx.rename("ts"))
    return cached_frame("t1", f"coinbase_btcusd_5m/{t0:%Y%m%d}", fetch, ttl=6 * 3600, meta={"url": "https://api.exchange.coinbase.com/products/BTC-USD/candles"})["close"]


cb = cb_candles()
bn = binance.klines("BTCUSDT", "5m", "spot", start=t0.strftime("%Y-%m-%d"))["close"]
dev = np.log(cb.reindex(bn.index.union(cb.index)).ffill()).sub(np.log(bn.reindex(bn.index.union(cb.index)).ffill())).dropna()
dev = dev - dev.rolling(288).median()                         # quita el basis USD/USDT de nivel (mediana 1 dia, causal)
path = np.exp(dev.abs().fillna(0).cumsum())                   # retorno de ventana = suma de |desvio| en 5m
btc_d = binance.klines("BTCUSDT", "1d", "spot")["close"]
rel = inc[inc["impact"].isin(["minor", "major", "critical"])]
wd = inc[inc["name"].str.contains("withdraw|trading|exchange|outage|unavailable|degraded|delay", case=False, regex=True) & inc["impact"].isin(["minor", "major", "critical"])]
common = dict(expected_sign=1, match=("hour",), n_placebo=2000, trade=False, regime_close=btc_d)
def ev(df):
    e = pd.DatetimeIndex(df["created_at"]); return e[(e >= path.index[0] + pd.Timedelta("1D")) & (e <= path.index[-1] - pd.Timedelta("7h"))]
E_all, E_wd = ev(rel), ev(wd)
variants = [
    {"name": "minor/major [0,+2h]", "description": "|desvio| Coinbase BTC-USD vs Binance BTCUSDT (5m, sin basis de nivel) en [creacion, +2h]; incidentes minor/major", "primary": True, "result": battery.event(path, E_all, "0h", "2h", **common)},
    {"name": "retiros-trading-demoras [0,+2h]", "description": "subconjunto con palabras clave withdraw/trading/outage/degraded/delay", "result": battery.event(path, E_wd, "0h", "2h", **common)},
    {"name": "minor/major [0,+6h]", "description": "ventana 6h", "result": battery.event(path, E_all, "0h", "6h", **common)},
]
n = len(E_all)
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T1 (apoyo a T5)", override=verdict.REFUTED,
    override_reason=f"REFUTADA por falta de potencia (n={n} incidentes en ~{(path.index[-1]-path.index[0]).days} dias): la API de Atlassian solo retiene los ultimos 50 incidentes y no hay historia alternativa; hace falta forward-collect.",
    data_sources=[{"name": "Coinbase status (Atlassian) api/v2/incidents.json + Coinbase Exchange candles 5m BTC-USD + Binance spot klines 5m", "url": "https://status.coinbase.com/api/v2/incidents.json",
                   "range": f"{path.index[0]:%Y-%m-%d}..{path.index[-1]:%Y-%m-%d}", "notes": "Retencion ~50 incidentes: Coinbase desde 2026-09-10, Kraken desde 2026-09-04, Gemini desde 2026-05-05. Wayback sin snapshots (CDX: 1 de coinbase 2026-05, 0 de kraken/gemini). history HTML renderizado por JS. page=N de la API repite los mismos 50."}],
    notes=f"Solo Coinbase (unico venue con velas publicas largas). n incidentes minor/major={n}, subconjunto retiros/trading/demoras={len(E_wd)}. El desvio incluye ruido USD/USDT (se resta la mediana de 1 dia). Muestra de ~7 semanas: forward-collect necesario para un test serio. Primaria declarada: |desvio| en [0,+2h], efecto esperado +. 3 variantes.")
print(doc["verdict"], doc["verdict_reasons"], n, len(E_wd))
