import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
import t1lib
from harness import battery, verdict
from harness.data import binance

ID, TITLE = "K1-06", "Mapa de niveles de liquidación reconstruido de OI + precio (imán hacia el cúmulo denso)"
sym = "BTCUSDT"
k = binance.klines(sym, "1h", "um")
m = t1lib.metrics_1h(sym)
oi = m["sum_open_interest"].reindex(k.index, method="ffill")              # OI en BTC, ultimo snapshot <= fin de hora
close, high, low = k["close"].to_numpy(), k["high"].to_numpy(), k["low"].to_numpy()
buyfrac = (k["taker_buy_base"] / k["volume"]).clip(0, 1).to_numpy()      # fraccion de agresion compradora = proxy de apertura long
doi = oi.diff().to_numpy()
LEV = np.array([5., 10., 20., 50., 100.]); WL = np.array([.20, .30, .25, .15, .10]); MMR = 0.005
AGE = 24 * 7                                                             # un nivel vive max 7 dias (si no fue barrido)
RANGE = 0.10                                                             # +-10% del spot
n = len(close)
liq_price = np.empty(0); size = np.empty(0); is_long = np.empty(0, dtype=bool); born = np.empty(0, dtype=int)
A = np.full(n, np.nan); DEN_UP = np.full(n, np.nan); DEN_DN = np.full(n, np.nan)
for t in range(n):
    if len(liq_price):                                                    # barrer niveles cruzados por el rango de la barra y vencidos
        dead = (is_long & (low[t] <= liq_price)) | (~is_long & (high[t] >= liq_price)) | (t - born > AGE)
        if dead.any():
            keep = ~dead
            liq_price, size, is_long, born = liq_price[keep], size[keep], is_long[keep], born[keep]
    if not np.isnan(doi[t]) and doi[t] > 0:                               # posiciones nuevas: OI creciente
        p = close[t]; new_long = doi[t] * buyfrac[t]; new_short = doi[t] * (1 - buyfrac[t])
        lp = p * (1 - 1 / LEV + MMR); sp = p * (1 + 1 / LEV - MMR)
        liq_price = np.concatenate([liq_price, lp, sp]); size = np.concatenate([size, new_long * WL, new_short * WL])
        is_long = np.concatenate([is_long, np.ones(5, bool), np.zeros(5, bool)]); born = np.concatenate([born, np.full(10, t)])
    if len(liq_price):
        p = close[t]
        up = size[(liq_price > p) & (liq_price <= p * (1 + RANGE)) & ~is_long].sum()     # liquidaciones de shorts por encima
        dn = size[(liq_price < p) & (liq_price >= p * (1 - RANGE)) & is_long].sum()      # liquidaciones de longs por debajo
        DEN_UP[t], DEN_DN[t] = up, dn
        if up + dn > 0:
            A[t] = (up - dn) / (up + dn)                                  # >0: mas liquidez de shorts arriba => imán alcista
ser = pd.Series(A, index=k.index).iloc[24 * 14:]
ser = ser.dropna()
fr = binance.funding_rate(sym)
ret24 = np.log(k["close"]).diff(24)
common = dict(close=k["close"], horizons=["4h", "12h", "48h"], expected_sign=1, funding=fr, n_perm=2000, vol_window=24 * 30, controls={"ret24": ret24})
rule = lambda s: np.where(s > 0.3, 1, np.where(s < -0.3, -1, 0))
# placebo: mismo mapa con asignacion de lado aleatoria (mismas masas por tiempo): intercambia up/dn con probabilidad 0.5 por barra
rng = np.random.default_rng(0); flip = rng.random(n) < 0.5
Ap = pd.Series(np.where(flip, -A, A), index=k.index).iloc[24 * 14:].dropna()
variants = [
    {"name": "asimetria-up-vs-down", "description": "(liq de shorts arriba - liq de longs abajo)/(suma) dentro de +-10%, mapa reconstruido de dOI+taker, 5 tiers; imán hacia el lado denso", "primary": True,
     "result": battery.continuous(ser, primary="12h", rule=rule, hold="12h", **common)},
    {"name": "placebo-lado-aleatorio", "description": "misma magnitud con lado aleatorio por barra (placebo de cumulos con la misma masa)", "result": battery.continuous(Ap, primary="12h", rule=rule, hold="12h", **common)},
    {"name": "asimetria-48h", "description": "primaria evaluada a 48h", "result": battery.continuous(ser, primary="48h", rule=rule, hold="48h", **common)},
]
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T1", data_sources=[
    {"name": "Binance UM daily metrics (OI) + klines 1h (high/low/taker_buy_base) BTCUSDT", "url": "https://data.binance.vision/?prefix=data/futures/um/daily/metrics/BTCUSDT/", "range": f"{ser.index[0]:%Y-%m-%d}..{ser.index[-1]:%Y-%m-%d}"}],
    notes="Reconstruccion tipo vendor (Coinglass/Hyblock) con supuestos del tester: leverage mix 5/10/20/50/100x con pesos .20/.30/.25/.15/.10, MMR 0.5%, apertura solo con dOI>0 repartida por la fraccion de taker-buy, niveles muertos al ser cruzados por high/low o a los 7 dias. Hyperliquid clearinghouseState solo da estado actual (sin historia) y no sirve para backtest. No hay datos reales de posiciones por tier. Primaria: 12h, regla |A|>0.3. 3 variantes.")
print(doc["verdict"], doc["verdict_reasons"])
