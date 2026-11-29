"""K3-06 — Migración del OI por strike (centro de masa hacia strikes altos => alcista), con proxy por volumen.

Ficha: docs/research/round3/k3-calendario-crossasset.md §K3-06.
El OI diario por strike no es público. Proxy = volumen acumulado negociado por instrumento (opciones BTC con 7-60 d a expirar,
calls y puts), usando solo trades anteriores a t. Centro de masa CM_t = sum(w*ln K)/sum(w). Para quitar el efecto mecánico del spot
se usa la migración EN EXCESO del spot: signal_t = [CM_t - CM_{t-1d}] - [ln S_t - ln S_{t-1d}].
Diseño fijado ANTES de mirar resultados:
- Señal diaria (UTC, publicada al cierre = t+1d 00:00), z causal 30d; expected_sign=+1 (migración al alza => retorno fwd positivo).
- Primaria: BTC, horizontes 1D/2D/3D (primaria 2D); regla long si z>1 / short si z<-1, hold 2D. IC parcial controlando rv.
- Variantes: share de volumen de calls OTM (K>S) menos puts OTM como alternativa; ETH.
- Validación del proxy vs OI real: no aplica a la serie diaria (solo hay 1 foto/mes); ver nota de K1-09.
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

ID, TITLE = "K3-06", "Migración del OI por strike (proxy por volumen acumulado)"
END = (pd.Timestamp.now(tz="UTC").normalize() - pd.Timedelta(days=1)).strftime("%Y-%m-%d")


def daily_signals(cur, start):
    t = load_trades(cur, start, END)
    t = t.assign(day=t.index.floor("D"), lk=np.log(t["strike"]))
    days = sorted(t["day"].unique())
    cum = {}  # instrumento -> (volumen acumulado, expiry, lnK)
    cm, otm = {}, {}
    for d in days:
        g = t[t["day"] == d]
        agg = g.groupby("instrument_name").agg(v=("amount", "sum"), e=("expiry", "first"), k=("lk", "first"), cp=("cp", "first"))
        for n, r in agg.iterrows():
            c = cum.get(n, [0.0, r.e, r.k, r.cp])
            c[0] += r.v
            cum[n] = c
        end = d + pd.Timedelta(days=1)
        alive = [(c[0], c[2], c[3]) for c in cum.values() if 7 <= (c[1] - end).total_seconds() / 86400 <= 60]
        if len(alive) < 10:
            continue
        w = np.array([a[0] for a in alive])
        lk = np.array([a[1] for a in alive])
        spot = float(g["index_price"].iloc[-1])
        cm[end] = (float((w * lk).sum() / w.sum()), np.log(spot))
        isc = np.array([a[2] == "C" for a in alive])
        otm_c = w[isc & (lk > np.log(spot))].sum()
        otm_p = w[(~isc) & (lk < np.log(spot))].sum()
        otm[end] = (otm_c - otm_p) / max(otm_c + otm_p, 1e-9)
    c = pd.DataFrame(cm, index=["cm", "ls"]).T.sort_index()
    mig = c["cm"].diff() - c["ls"].diff()
    zc = lambda s: ((s - s.rolling(30).mean()) / s.rolling(30).std()).dropna()  # noqa: E731
    return zc(mig.dropna()), zc(pd.Series(otm).sort_index().diff().dropna())


zb, ob = daily_signals("BTC", "2019-03-30")
ze, _ = daily_signals("ETH", "2020-03-20")
pb = binance.klines("BTCUSDT", "1h", "spot", start="2019-03-01")["close"]
pe = binance.klines("ETHUSDT", "1h", "spot", start="2020-03-01")["close"]
rule = lambda s: np.where(s > 1, 1, np.where(s < -1, -1, 0))  # noqa: E731
mk = lambda sig, p: battery.continuous(sig, p, horizons=["1D", "2D", "3D"], primary="2D", expected_sign=1, max_age="2D",  # noqa: E731
                                       rule=rule, hold="2D", n_perm=2000, vol_window=168)
variants = [
    {"name": "BTC_cm", "primary": True, "description": "BTC migración del centro de masa en exceso del spot", "result": mk(zb, pb)},
    {"name": "BTC_otm_share", "description": "BTC cambio en (calls OTM - puts OTM)/total", "result": mk(ob, pb)},
    {"name": "ETH_cm", "description": "ETH migración del centro de masa", "result": mk(ze, pe)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(
    ID, TITLE, variants=variants, tester="T2",
    data_sources=[
        {"name": "Deribit history API trades de opciones (proxy de OI)", "url": "https://history.deribit.com/api/v2/public/get_last_trades_by_currency_and_time",
         "range": f"{zb.index[0]:%Y-%m-%d}..{zb.index[-1]:%Y-%m-%d}"},
        {"name": "Binance spot klines 1h", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/", "range": "2019-03.."}],
    notes=("OI diario por strike no existe gratis (solo 1 foto/mes en Tardis). El proxy usa volumen ACUMULADO (no distingue aperturas de cierres), "
           "por lo que la migración medida es del flujo negociado, no del OI. Resultado indicativo, no definitivo."))
print(doc["verdict"], doc["verdict_reasons"])
