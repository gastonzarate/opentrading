"""K2-10 — Cadencia de mints de USDC (Circle) como señal de entrada de capital.

Datos: eventos `Mint` y `Burn` del contrato USDC (0xA0b8…eB48) vía RPC público de archivo (rpc.mevblocker.io, sin key;
harness/data/evm_logs.py), bloque -> tiempo por interpolación (anclas cada 50 000 bloques; error < minutos). BigQuery no hacía falta.
Alcance (declarado): SOLO USDC y hasta el bloque 23 000 000 (~2025-07). Los `Issue` de USDT (Tether) no devolvieron eventos en los rangos probados (el contrato emite
otros eventos desde 2023) y no se pudo verificar su ABI; no se testea.

Diseño fijado ANTES de mirar resultados:
- Serie diaria UTC de monto minteado y número de mints; señal conocida al cierre del día (índice = 00:00 UTC siguiente).
- Primaria: z del monto minteado a 7 días contra los 90 días previos (aceleración de la tasa de mints). expected_sign = +1
  (capital entrando), horizontes 1D, 3D, 7D; primario 3D. Regla: long si z>1, si no flat, hold 3D.
- Control de aporte marginal (exigido por la ficha): z del cambio NETO de supply a 7 días (mints − burns de USDC) y vol
  realizada; el 'partial' del veredicto controla ambos (partial_all_controls).
- Variantes: (1) z monto 7d [primaria], (2) z número de mints 7d, (3) z del supply neto 7d (el nivel ya refutado/débil en §4d).
"""
# RÉPLICA no oficial (T3 / apoyo a T5): el veredicto oficial de esta hipótesis es de otro tester (ver results/extra/*_T3-replica.json).
# Re-correr este script escribiría results/<ID>.json (oficial); no hacerlo sin cambiar el destino.
import sys

import _t3 as t
import numpy as np
import pandas as pd
from harness.data import evm_logs as ev

SUPPORT = "T3 (apoyo a T5)"
ID, TITLE = "K2-10", "Stablecoin Mint/Redeem Authorization Timing (USDC)"
USDC = "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"
MINT = "0xab8530f87dc9b59234c4623bf917212bb2536d647574c8e7e5da92c2ede0c9f8"
BURN = "0xcc16f5dbb4873280815c1ee09dbd06736cffcc184412cf7a71a0fdb75d397ca5"
LO = 6_082_000
HI = 23_000_000  # bloque ~ 2025-07: tope de la descarga (el RPC público limita la velocidad)
m, b = ev.get_logs(USDC, MINT, LO, HI), ev.get_logs(USDC, BURN, LO, HI)
for d in (m, b):
    d["ts"] = ev.block_times(d["block"], LO, HI)
    d["amt"] = d["data"].map(lambda x: int(x[-64:], 16) / 1e6)  # el último word es el monto (6 decimales)
daily = lambda d, col, how: d.set_index("ts")[col].resample("1D").agg(how).fillna(0.0)  # noqa: E731
ma, mc, ba = daily(m, "amt", "sum"), daily(m, "amt", "count"), daily(b, "amt", "sum")
idx = pd.date_range(ma.index[0], ma.index[-1], freq="1D")
ma, mc, ba = ma.reindex(idx, fill_value=0.0), mc.reindex(idx, fill_value=0.0), ba.reindex(idx, fill_value=0.0)
z = lambda s: (s - s.rolling(90).mean()) / s.rolling(90).std()  # noqa: E731
z_amt, z_cnt = z(ma.rolling(7).sum()), z(mc.rolling(7).sum())
z_net = z((ma - ba).rolling(7).sum())
for s in (z_amt, z_cnt, z_net):
    s.index = s.index + pd.Timedelta("1D")  # disponible al cierre del día
px, fr = t.btc("1d"), t.funding()
kw = dict(close=px, horizons=["1D", "3D", "7D"], primary="3D", expected_sign=1, n_perm=5000, funding=fr)
rule = lambda s: np.where(s > 1, 1.0, 0.0)  # noqa: E731
ctrl = {"net_supply_z": z_net}
variants = [
    {"name": "z_mint_amount_7d", "primary": True, "description": "z monto minteado 7d; control: supply neto 7d", "result": t.battery.continuous(z_amt.dropna(), rule=rule, hold="3D", controls=ctrl, **kw)},
    {"name": "z_mint_count_7d", "description": "z número de mints 7d", "result": t.battery.continuous(z_cnt.dropna(), controls=ctrl, **kw)},
    {"name": "z_net_supply_7d", "description": "z supply neto (mint−burn) 7d", "result": t.battery.continuous(z_net.dropna(), **kw)},
]
r = variants[0]["result"]["horizons"]["3D"]
if r.get("partial_all_controls"):
    r["partial"] = r["partial_all_controls"]  # aporte marginal sobre supply neto y vol
t.finalize(ID, TITLE, variants, [
    {"name": "RPC público de archivo (eth_getLogs) — USDC Mint/Burn", "url": "https://rpc.mevblocker.io", "range": f"{ma.index[0]:%Y-%m-%d}..{ma.index[-1]:%Y-%m-%d} ({len(m)} mints, {len(b)} burns)"},
    t.src(t.SRC_BINANCE, px), t.src(t.SRC_FUND, fr)],
    notes=(f"{len(m)} mints y {len(b)} burns de USDC. Solo USDC (USDT Issue no verificable). El veredicto usa el IC parcial controlando supply neto 7d y vol. "
           "Tiempo de bloque interpolado (error de minutos), irrelevante para señal diaria. Mints de USDC ocurren también por mecánica de Circle (rebalanceos), no solo demanda."),
    tester=SUPPORT)
