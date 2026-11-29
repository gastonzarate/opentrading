import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
from harness import battery, verdict
from harness.data import binance

ID, TITLE = "K2-25", "Flujo pre-settlement de funding (reloj de corte) en los 30 min previos"
sym = "BTCUSDT"
px = binance.klines(sym, "5m", "um", start="2020-01-01")["close"]
fr = binance.funding_rate(sym)
fr = fr[fr.index.minute == 0]
# En t0 = settlement - 30min el funding final aun no se conoce: se usa el ultimo liquidado (t0 - 8h-30min..) como proxy causal de la presion.
prev = fr.shift(1)                              # funding del settlement anterior, conocido desde su fundingTime
t0 = fr.index - pd.Timedelta("30min")
press = pd.Series(-np.sign(prev.values), index=t0).dropna()        # f>0 -> pagadores (longs) salen -> presion vendedora
mag = pd.Series((-np.sign(prev.values) * prev.abs().values), index=t0).dropna()
plac_idx = t0 - pd.Timedelta("4h")
plac = pd.Series(-np.sign(prev.values), index=plac_idx).dropna()
common = dict(close=px, horizons=["15min", "30min", "1h"], expected_sign=1, funding=fr, n_perm=2000, vol_window=288 * 30, max_age="5min")
rule = lambda s: np.where(s > 0, 1, np.where(s < 0, -1, 0))
variants = [
    {"name": "presion-30min-pre-settlement", "description": "signo de presion (-sign del ultimo funding) en settlement-30m; retorno fwd 30m hasta el corte", "primary": True,
     "result": battery.continuous(press, primary="30min", rule=rule, hold="30min", **common)},
    {"name": "presion*magnitud", "description": "presion ponderada por |funding previo|", "result": battery.continuous(mag, primary="30min", **common)},
    {"name": "placebo-4h-antes", "description": "misma señal 4h antes del corte (sin marca)", "result": battery.continuous(plac, primary="30min", rule=rule, hold="30min", **common)},
    {"name": "presion-contraria", "description": "signo opuesto (reversion pre-corte), por transparencia", "result": battery.continuous(press, primary="30min", **{**common, "expected_sign": -1})},
]
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T1", data_sources=[
    {"name": "Binance UM klines 5m + fundingRate", "url": "https://data.binance.vision/?prefix=data/futures/um/monthly/klines/BTCUSDT/5m/", "range": f"{px.index[0]:%Y-%m-%d}..{px.index[-1]:%Y-%m-%d}"}],
    notes="Solo reloj de Binance (00/08/16 UTC, FAQ de funding); no se comparo skew entre venues (el 'clock skew' entre venues no es testeable gratis: Bybit y OKX usan los mismos 00/08/16 UTC para BTC). Barras de 5m: no es sub-minuto, no se marca research-only. Primaria declarada: presion 30m pre-corte, horizonte 30m. 4 variantes. Lectura: IC +0.038 (p=0.001, IS 0.037 / OOS 0.040, sobrevive vol). El efecto es especifico del reloj de corte: la re-corrida independiente de R con placebo de las otras 45 medias horas del dia da +0.002 (n=112168) contra +0.038 en el slot pre-corte (diferencia p=0.002 por permutacion de etiquetas; review/T1_rerun.py, commit a866ef0). El placebo de 4h antes (+0.025) cae en otro borde de sesion y subestima la diferencia. Trade neto -6.4 bp (bruto +1.7 bp contra 8 bp de costo; Sharpe -3.7 en mi P&L): DÉBIL-REAL como feature; candidata a señal de timing de ejecucion (cuando entrar/salir para pagar menos slippage), no a trade aislado.")
print(doc["verdict"], doc["verdict_reasons"])
