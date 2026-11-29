import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
import t1lib
from harness import battery, verdict
from harness.data import binance

ID, TITLE = "K1-01", "Pendiente de la curva de funding (perp vs trimestral COIN-M anualizado)"
perp = binance.klines("BTCUSD_PERP", "1h", "cm")["close"]
fr = binance.funding_rate("BTCUSD_PERP", "cm")
q = t1lib.cm_quarterlies("BTCUSD")
exp = {k: pd.Timestamp("20" + k.split("_")[1], tz="UTC") + pd.Timedelta(hours=8) for k in q}
days = pd.date_range(perp.index[0].normalize() + pd.Timedelta(days=1), perp.index[-1].normalize(), freq="D", tz="UTC")
rows = []
for t in days:                                  # una decision por dia a las 00:00 UTC (todas las series conocidas en t)
    cands = [(e, k) for k, e in exp.items() if (e - t).days >= 10 and k in q]
    if not cands:
        continue
    e, k = min(cands)
    s = q[k]; s = s[s.index <= t]
    if not len(s) or (t - s.index[-1]) > pd.Timedelta("2h"):
        continue
    p = perp[perp.index <= t]
    if (t - p.index[-1]) > pd.Timedelta("2h"):
        continue
    ndays = (e - t).total_seconds() / 86400
    basis_ann = (s.iloc[-1] / p.iloc[-1] - 1) * 365 / ndays
    f = fr[fr.index <= t].iloc[-3:]
    rows.append((t, basis_ann, f.mean() * 3 * 365, k))
d = pd.DataFrame(rows, columns=["ts", "basis_ann", "fund_ann", "contract"]).set_index("ts")
spread = d["fund_ann"] - d["basis_ann"]
z = (spread - spread.rolling(30).mean()) / spread.rolling(30).std()
common = dict(close=perp, horizons=["1D", "2D", "3D"], expected_sign=-1, funding=fr, n_perm=2000, vol_window=24 * 30, controls={"fund": d["fund_ann"]}, max_age="2h")
rule = lambda s: np.where(s > 2, -1, np.where(s < -2, 0, 0))  # perp caro => short; perp barato solo como filtro (sin posicion)
variants = [
    {"name": "z30-fund-menos-basis", "description": "z30d de (funding perp anualizado - base anualizada del trimestral frontal >=10d); short si z>2", "primary": True,
     "result": battery.continuous(z.dropna(), primary="2D", rule=rule, hold="2D", **common)},
    {"name": "spread-crudo", "description": "spread sin normalizar", "result": battery.continuous(spread.dropna(), primary="2D", **common)},
    {"name": "solo-basis", "description": "solo la base anualizada (control: aporta el funding?)", "result": battery.continuous(d["basis_ann"].dropna(), primary="2D", **common)},
]
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T1", data_sources=[
    {"name": "Binance COIN-M BTCUSD trimestrales vencidos (klines 1h) + BTCUSD_PERP klines + fundingRate", "url": "https://data.binance.vision/?prefix=data/futures/cm/monthly/klines/",
     "range": f"{d.index[0]:%Y-%m-%d}..{d.index[-1]:%Y-%m-%d}", "notes": "Octubre 2026 de contratos vivos no esta en vision mensual; la muestra termina al ultimo mes cerrado de cada contrato."}],
    notes="Primaria declarada: z30d del spread (funding anualizado perp - base anualizada del trimestral frontal con >=10 dias), horizonte 2D, short si z>2. Decision diaria 00:00 UTC. 3 variantes. Solo COIN-M (BTC); los trimestrales USDT-M no se probaron.")
print(doc["verdict"], doc["verdict_reasons"], len(d))
