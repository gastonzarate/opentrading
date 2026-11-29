import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
from harness import battery, verdict, stats
from harness.data import binance

ID, TITLE = "K3-03", "Funding pre-expiry de opciones (Deribit) y reversión post-expiry"
sym = "BTCUSDT"
px = binance.klines(sym, "1h", "um")["close"]
fr = binance.funding_rate(sym)
fr = fr[fr.index.minute == 0]
lp = np.log(px)


def last_fridays(start="2019-10-01", end=None):
    end = end or pd.Timestamp.now(tz="UTC").normalize()
    out = []
    for m in pd.period_range(start, end.tz_convert(None), freq="M"):
        d = pd.date_range(m.start_time, m.end_time, freq="D")
        fri = d[d.dayofweek == 4][-1]
        t = pd.Timestamp(fri.year, fri.month, fri.day, 8, tz="UTC")   # Deribit expira 08:00 UTC
        if t < end:
            out.append(t)
    return pd.DatetimeIndex(out)


exp_all = last_fridays()
exp_q = exp_all[exp_all.month.isin([3, 6, 9, 12])]
# estadistico: media de los 3 fundings de (t-24h, t]; z contra la misma estadistica de los 60 dias previos a las 08:00
stat = fr.rolling(3).mean()
at08 = stat[stat.index.hour == 8]
z08 = ((at08 - at08.rolling(60).mean().shift(1)) / at08.rolling(60).std().shift(1)).dropna()
sig_exp = z08.reindex(exp_all).dropna()
sig_q = z08.reindex(exp_q).dropna()
common = dict(close=px, horizons=["6h", "12h", "24h"], expected_sign=-1, funding=fr, n_perm=2000, vol_window=24 * 30, max_age="30min")
rule = lambda s: np.where(s > 1, -1, 0)
variants = [
    {"name": "expiries-mensuales-z60", "description": "z60d del funding medio 24h pre-expiry (ultimo viernes de cada mes 08:00 UTC); short si z>1", "primary": True,
     "result": battery.continuous(sig_exp, primary="12h", rule=rule, hold="12h", **common)},
    {"name": "solo-trimestrales", "description": "idem, solo expiries trimestrales (mar/jun/sep/dic)", "result": battery.continuous(sig_q, primary="12h", rule=rule, hold="12h", **common)},
    {"name": "control-todos-los-dias-08UTC", "description": "misma z a las 08:00 UTC de TODOS los dias (control sin calendario)", "result": battery.continuous(z08, primary="12h", rule=rule, hold="12h", **common)},
]
# permutacion de fechas de expiry: IC al 12h con 85 fechas 08:00 aleatorias (1000 reps) vs IC observado
f12 = (lp.shift(-12) - lp).reindex(z08.index)  # fwd 12h desde cierre de la barra de las 08:00
ev = z08.reindex(exp_all).dropna(); obs = stats.spearman(ev.values, f12.reindex(ev.index).values)
rng = np.random.default_rng(0); dist = []
for _ in range(1000):
    pick = z08.index[rng.choice(len(z08), size=len(ev), replace=False)]
    dist.append(stats.spearman(z08.reindex(pick).values, f12.reindex(pick).values))
p_dates = float((np.sum(np.abs(dist) >= abs(obs)) + 1) / (len(dist) + 1))
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T1", data_sources=[
    {"name": "Binance UM fundingRate + klines 1h; calendario de expiries Deribit (ultimo viernes del mes 08:00 UTC, convencion documentada)", "url": "https://docs.deribit.com/", "range": f"{exp_all[0]:%Y-%m-%d}..{exp_all[-1]:%Y-%m-%d}"}],
    notes=f"Primaria declarada: expiries mensuales, horizonte 12h, short si z>1. n eventos={len(sig_exp)} (potencia baja, ~85). Permutacion de fechas de expiry (1000 reps, mismas n fechas 08:00 al azar): IC observado {obs:.3f}, p={p_dates:.3f}. 3 variantes. Calendario derivado de la convencion de Deribit; no se descargo get_instruments historico.")
print(doc["verdict"], doc["verdict_reasons"], obs, p_dates)
