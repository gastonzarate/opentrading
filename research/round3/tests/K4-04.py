"""K4-04 — Bad-Debt / Insolvency Flag Spillover (Aave V3 -> token AAVE).

Ficha: docs/research/round3/k4-defi-lag.md §K4-04.
Diseño fijado ANTES de mirar resultados:
- Datos: los mismos snapshots que K4-01 (getUserAccountData de prestatarios >= USD 5 M, cada 2 días). Bad debt (proxy observable) = Σ max(0, deuda USD - colateral USD)
  de posiciones con deuda > 0 y colateral < deuda (insolventes aún sin liquidar/cerrar). Ratio = bad debt / deuda total seguida.
  No se leen los eventos de 'deficit' de Aave (v3.3+) ni dashboards de Chaos/Gauntlet (gated).
- Evento: snapshot donde bad debt sube >= USD 50 000 respecto al snapshot previo; eventos separados >= 7 días (greedy).
- Objetivo: AAVEUSDT spot 1h (token de gobernanza). CAR [0,+120h]. expected_sign=-1. Placebo por régimen+hora (battery.event).
- Variantes (2): evento ≥ USD 50 k [primaria]; evento ≥ USD 200 k. Continua: z del ratio vs AAVE 1D/3D/5D (expected -1).
- SUB-POWERED esperable: n declarado en el JSON; si n<5 el harness lo marca REFUTADA por muestra insuficiente (no por evidencia en contra).
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from harness import battery, verdict  # noqa: E402
from harness.data import binance, chain  # noqa: E402

ID, TITLE = "K4-04", "Bad-Debt / Insolvency Flag Spillover"
s = chain.aave_user_snapshots()
s = s[(s.debt_usd > 1.0) & np.isfinite(s.hf)]
und = s[s.coll_usd < s.debt_usd]
bad = (und["debt_usd"] - und["coll_usd"]).groupby(und["ts"]).sum().reindex(s["ts"].unique(), fill_value=0.0).sort_index()
tot_debt = s.groupby("ts")["debt_usd"].sum().reindex(bad.index)
ratio = (bad / tot_debt)
aave1h = binance.klines("AAVEUSDT", "1h", "spot")["close"]
aave1d = binance.klines("AAVEUSDT", "1d", "spot")["close"]


def events(th):
    jump = bad.diff()
    cand = jump[jump >= th].index
    out, last = [], None
    for t in cand:
        if last is None or t - last >= pd.Timedelta("7D"):
            out.append(t); last = t
    return pd.DatetimeIndex(out)


e50, e200 = events(5e4), events(2e5)
print("eventos >=50k:", len(e50), "; >=200k:", len(e200)); print("bad debt máx:", float(bad.max()))
z = (ratio - ratio.rolling(45, min_periods=20).mean()) / ratio.rolling(45, min_periods=20).std()
variants = [
    {"name": "ev50k", "primary": True, "description": f"salto bad debt >= USD 50k (n={len(e50)}), CAR AAVE [0,120h]",
     "result": battery.event(aave1h, e50, "0h", "120h", expected_sign=-1, n_placebo=3000)},
    {"name": "ev200k", "description": f"salto >= USD 200k (n={len(e200)})", "result": battery.event(aave1h, e200, "0h", "120h", expected_sign=-1, n_placebo=3000)},
    {"name": "ratio_z", "description": "z45 snapshots del ratio bad-debt/deuda vs AAVE 1D/3D/5D",
     "result": battery.continuous(z.dropna(), close=aave1d, horizons=["1D", "3D", "5D"], primary="3D", expected_sign=-1, n_perm=3000)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T4", override=verdict.REFUTED,
    override_reason="❌ REFUTADA por falta de potencia (n=0 eventos de bad debt observables en snapshots getUserAccountData de prestatarios >=USD 5M, máx USD 8; réplica de T1 con DeficitCreated n=4 días >1k USD, IC 3D -0.023 p=0.74). No es evidencia contra el mecanismo.", data_sources=[
    {"name": "Aave V3 Pool.getUserAccountData (eth_call histórico, RPC público) para prestatarios >= USD 5 M", "url": "https://aave.com/docs/aave-v3/smart-contracts/view-contracts",
     "range": f"{bad.index[0]:%Y-%m-%d}..{bad.index[-1]:%Y-%m-%d} ({len(bad)} snapshots)"},
    {"name": "Binance spot AAVEUSDT 1h / 1d", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/AAVEUSDT/", "range": f"{aave1h.index[0]:%Y-%m-%d}..{aave1h.index[-1]:%Y-%m-%d}"},
    {"name": "Chaos Labs / Gauntlet risk dashboards", "url": "https://community.chaoslabs.xyz/aave/risk/overview", "range": "no usado: gated"}],
    notes=f"REFUTADA por falta de potencia (n=0 eventos observables). No es evidencia contra el mecanismo. SUB-POWERED. Eventos ≥50k: {len(e50)}, ≥200k: {len(e200)}; bad debt máx observada USD {float(bad.max()):,.0f}. Proxy de posiciones insolventes entre snapshots (2 días), no el deficit contable del protocolo.")
print(doc["verdict"], doc["verdict_reasons"])
