"""K4-01 — Lending Liquidation Cascade Proximity (densidad de colateral cerca de HF=1 en Aave V3).

Ficha: docs/research/round3/k4-defi-lag.md §K4-01.
Diseño fijado ANTES de mirar resultados:
- Datos: sin subgraph (The Graph exige GRAPH_API_KEY, no disponible). Se reconstruye con on-chain exacto: (1) eventos Borrow del pool Aave V3 mainnet
  (eth_getLogs) para saber quién toma deuda; (2) Pool.getUserAccountData(user) con eth_call histórico (HF, colateral y deuda en USD con los
  precios del oráculo de Aave de ese bloque) cada 2 días a las 00:00 UTC para los prestatarios con >= USD 5 M prestados acumulados hasta el día previo
  (conjunto causal; cubre ~97 % del volumen prestado). Cada snapshot se conoce en su bloque.
- Señal primaria: densidad = Σ colateral USD de posiciones con 1 <= HF < 1.10 / Σ colateral USD de las posiciones con deuda (del conjunto seguido).
  Aproxima 'colateral a -10 % de liquidación' para colateral volátil; incluye posiciones con colateral estable (no se separa la composición).
  Percentil rolling (expanding, mín 60 snapshots) y z-score de 90 snapshots.
- Objetivo: ETHUSDT spot 1d. expected_sign=-1 (más colateral al borde de liquidación -> cascada bajista). Horizontes 1D,2D,3D; primario 2D.
  Controles: funding ETH 7d + vol realizada 30d (protocolo) y retorno ETH de 7d previo.
- Regla P&L: densidad en decil alto (percentil > 0.9) -> short ETH, hold 2D, funding ETH perp.
- Variantes (4): z90 densidad 10 % [primaria]; z90 densidad 5 %; percentil de densidad 10 %; cambio entre snapshots de la densidad 10 %.
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from harness import battery, verdict  # noqa: E402
from harness.data import binance, chain  # noqa: E402

ID, TITLE = "K4-01", "Lending Liquidation Cascade Proximity"
s = chain.aave_user_snapshots()
s = s[(s.debt_usd > 1.0) & np.isfinite(s.hf)]
g = s.groupby("ts")
tot = g["coll_usd"].sum()
d10 = s[(s.hf >= 1.0) & (s.hf < 1.10)].groupby("ts")["coll_usd"].sum().reindex(tot.index, fill_value=0.0)
d05 = s[(s.hf >= 1.0) & (s.hf < 1.05)].groupby("ts")["coll_usd"].sum().reindex(tot.index, fill_value=0.0)
dens10, dens05 = d10 / tot, d05 / tot
dens10, dens05 = dens10[tot > 5e7], dens05[tot > 5e7]
z = lambda x, w=90: (x - x.rolling(w, min_periods=45).mean()) / x.rolling(w, min_periods=45).std()  # noqa: E731
pct = dens10.expanding(min_periods=60).apply(lambda a: (a[:-1] < a[-1]).mean(), raw=True)
px = binance.klines("ETHUSDT", "1d", "spot")["close"]
fr = binance.funding_rate("ETHUSDT", "um")
ret7 = np.log(px).diff(7)
rule = lambda v: np.where(v > 0.9, -1.0, 0.0)  # noqa: E731
common = dict(close=px, horizons=["1D", "2D", "3D"], primary="2D", expected_sign=-1, controls={"eth_funding_7d": fr.rolling(21).mean(), "ret7d_prev": ret7}, n_perm=3000)
variants = [
    {"name": "dens10_z90", "primary": True, "description": "z90 de densidad (1<=HF<1.10); percentil>0.9 -> short ETH hold 2D",
     "result": battery.continuous(z(dens10).dropna(), rule=lambda v: np.where(v > 1.28, -1.0, 0.0), hold="2D", funding=fr, **common)},
    {"name": "dens05_z90", "description": "z90 densidad HF<1.05", "result": battery.continuous(z(dens05).dropna(), **common)},
    {"name": "dens10_pct", "description": "percentil expanding densidad 10 %", "result": battery.continuous(pct.dropna(), **common)},
    {"name": "dens10_diff", "description": "cambio de densidad 10 % entre snapshots", "result": battery.continuous(dens10.diff().dropna(), **common)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T4", data_sources=[
    {"name": "Aave V3 Pool.getUserAccountData (eth_call histórico, RPC público mevblocker) para prestatarios >= USD 5 M", "url": "https://aave.com/docs/aave-v3/smart-contracts/view-contracts",
     "range": f"{dens10.index[0]:%Y-%m-%d}..{dens10.index[-1]:%Y-%m-%d} ({len(dens10)} snapshots c/2 días; {s.user.nunique()} usuarios distintos)"},
    {"name": "Aave V3 Pool Borrow events (eth_getLogs RPC público)", "url": "https://etherscan.io/address/0x87870Bca3F3fD6335C3F4ce8392D69350B4fA4E2#events", "range": "2023-01..2026-10 (904 k eventos)"},
    {"name": "Binance spot ETHUSDT 1d / funding", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/ETHUSDT/1d/", "range": f"{px.index[0]:%Y-%m-%d}..{px.index[-1]:%Y-%m-%d}"},
    {"name": "The Graph Aave V3 subgraph", "url": "https://github.com/LeviScoffie/aave-protocol-subgraphs", "range": "no usado: exige GRAPH_API_KEY"}],
    notes="Solo Aave V3 Ethereum core; solo prestatarios grandes (el conjunto crece con el tiempo y puede incluir cuentas de estrategias de loop con HF muy cerca de 1 de forma permanente). "
          "HF cercano a 1 no distingue colateral ETH de colateral estable. Muestreo cada 2 días.")
print(doc["verdict"], doc["verdict_reasons"])
