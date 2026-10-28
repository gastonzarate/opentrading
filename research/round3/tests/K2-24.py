"""K2-24 — Burn trimestral programado de BNB (auto-burn).

Fuente: API pública de bnbburn.info (NodeReal autoburn-ui): /api/getQuarterBurns -> por trimestre: burnDate, amount (BNB),
medianPrice, txLink. Otros tokens con burns datados no hay públicos en forma de calendario (el resto de la ficha, p. ej.
buyback-and-burn de FTT/HT/LEO, no tiene fecha anunciada ex ante) -> el test cubre BNB, único con fórmula y calendario públicos.

Diseño fijado ANTES de mirar resultados:
- Serie: BNBUSDT / BTCUSDT diario (Binance spot) -> CAR relativa a BTC (controla el mercado). Régimen del placebo: 200dMA de BTC.
- Primaria (causal): ventana [−5d, 0] anclada al día NOMINAL 17 del primer mes del trimestre siguiente (ene/abr/jul/oct), que
  es el calendario conocido ex ante (los burns reales caen entre el 15 y el 24). expected_sign=+1 ('buy the rumor').
- Variantes: (2) [−5d,0] anclada a la fecha real del burn (ex post: look-ahead en la fecha, solo como referencia);
  (3) [0,+5d] tras la fecha real (venta de la noticia, causal una vez publicada); (4) IC continuo: tamaño del burn relativo
  al trimestre previo vs CAR [0,+5d].
- El burn se usa también como precio del trimestre (medianPrice), pero NO como señal.
"""
import _t3 as t
import numpy as np
import pandas as pd
from harness.cache import cached_frame
from harness.http import get_json
from harness.data import binance

SUPPORT = "T3 (apoyo a T5)"
ID, TITLE = "K2-24", "Scheduled Token Burn Countdown (BNB auto-burn)"
URL = "https://www.bnbburn.info/api/getQuarterBurns"


def fetch():
    q = get_json(URL)["quarters"]
    df = pd.DataFrame(q)[["name", "amount", "medianPrice", "burnDate", "txLink", "startTime", "endTime"]]
    return df


burns = cached_frame("bnbburn", "quarters", fetch, ttl=24 * 3600.0, meta={"url": URL})
burns = burns.dropna(subset=["burnDate"]).copy()
burns["burn"] = pd.to_datetime(burns["burnDate"]).dt.tz_localize("UTC").dt.as_unit("ns")
burns["amount"] = pd.to_numeric(burns["amount"])
burns = burns.sort_values("burn")
bnb = binance.klines("BNBUSDT", "1d", "spot")["close"]
btc = t.btc("1d")
ratio = (bnb / btc.reindex(bnb.index)).dropna()
fr = t.funding()
nominal = pd.DatetimeIndex([pd.Timestamp(b.year, b.month, 17, tz="UTC") for b in burns["burn"]]).as_unit("ns")
ev_nom = nominal[(nominal - pd.Timedelta("6D") > ratio.index[0] + pd.Timedelta("201D")) & (nominal + pd.Timedelta("6D") < ratio.index[-1])]
ev_act = pd.DatetimeIndex(burns["burn"])
ev_act = ev_act[(ev_act - pd.Timedelta("6D") > ratio.index[0] + pd.Timedelta("201D")) & (ev_act + pd.Timedelta("6D") < ratio.index[-1])]
kw = dict(close=ratio, expected_sign=1, n_placebo=5000, regime_close=btc, match=("regime",), trade=True, cost_rt=0.0016)  # par BNB/BTC: 2 patas x 0.08 %
variants = [
    {"name": "pre5d_nominal17", "primary": True, "description": "[−5d,0] vs día nominal 17 (causal), BNB/BTC",
     "result": t.battery.event(start_off="-5D", end_off="0D", events=ev_nom, **kw)},
    {"name": "pre5d_actual", "description": "[−5d,0] vs fecha real del burn (ex post)", "result": t.battery.event(start_off="-5D", end_off="0D", events=ev_act, **kw)},
    {"name": "post5d_actual", "description": "[0,+5d] tras el burn (esperado −: vender la noticia)", "result": t.battery.event(start_off="0D", end_off="5D", events=ev_act, **{**kw, "expected_sign": -1})},
]
t.finalize(ID, TITLE, variants, [
    {"name": "bnbburn.info /api/getQuarterBurns (NodeReal)", "url": URL, "range": f"{burns['burn'].iloc[0]:%Y-%m-%d}..{burns['burn'].iloc[-1]:%Y-%m-%d} ({len(burns)} burns)"},
    t.src({"name": "Binance spot BNBUSDT 1d", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/BNBUSDT/1d/"}, bnb), t.src(t.SRC_BINANCE, btc)],
    notes=(f"{len(ev_nom)} burns usables (nominal) de {len(burns)} publicados. Fechas reales entre el 15 y 24 del mes: la ventana pre se ancla al día 17 nominal. "
           "Costo por 2 patas (0.16 % RT, par BNB/BTC). Sesgo de supervivencia: BNB existe y es líquido hoy. La variante post [0,+5d] se ancla a las 00:00 UTC del día del burn y arranca <1 día antes de que la tx sea pública (referencia, no causal estricta); la primaria (día nominal 17) sí es causal. Solo BNB (único burn trimestral con fórmula y calendario públicos). tester=T3 (apoyo a T5)."), vol_type=False, tester=SUPPORT)
