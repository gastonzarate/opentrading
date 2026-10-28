"""K2-06 — Ventana 'propuesta aprobada -> ejecución' (timelock) de gobernanza on-chain: Compound y Uniswap.

Datos (RPC público de archivo, sin key; harness/data/evm_logs.py): eventos de los contratos Governor
 · Compound GovernorAlpha 0xc0dA01a0… y GovernorBravo 0xc0Da0293…  · Uniswap GovernorBravo 0x408ED635…
topic0 verificados empíricamente por conteo: ProposalQueued 0x9a2e42fd… (Alpha 34, Bravo 165, Uniswap 40) = ProposalExecuted 0x712ae138…
(34/161/40); ProposalCreated 0x7d84a626… (en Bravo 212 creadas -> ~47 sin pasar); data de Created: word6=startBlock, word7=endBlock.
Tally/Snapshot no sirven aquí: Tally exige key y Snapshot es off-chain (sin timelock).

Diseño fijado ANTES de mirar resultados:
- Evento 'aprobada': ProposalQueued (pasó la votación y entró al timelock). available_at = hora del bloque de Queued. Entrada en el primer
  cierre diario >= ese instante. Activo: token de gobernanza (COMP, UNI) relativo a BTC. expected_sign = +1 (posicionarse long en la ventana).
  Ventana [0,+3d] (timelock de 2 días + 1 día tras la ejecución, ficha: 'ejecución+1d').
- Control 'no pasó' (de la ficha): propuestas ProposalCreated sin Queued, anclas en el fin de la votación (endBlock); misma ventana.
  Se reporta la diferencia aprobadas − fallidas con permutación de etiquetas.
- Placebo principal: ventanas aleatorias del mismo token (mismo régimen BTC, sin tocar eventos), 5000 réplicas (pooled_event).
- Variantes: (1) aprobadas [0,+3d] [primaria]; (2) aprobadas [0,+1d]; (3) fallidas [0,+3d]; (4) aprobadas [−2d,+1d] (diagnóstico ex ante no operable:
  el voto se cierra horas/días antes del Queued).
- Limitación: no se segmenta económica vs cosmética (requiere leer las calldatas); Aave (ABI distinto) no incluido; potencia limitada.
- Tiempos de bloque por interpolación (error de minutos), irrelevante con velas diarias.
"""
# RÉPLICA no oficial (T3 / apoyo a T5): el veredicto oficial de esta hipótesis es de otro tester (ver results/extra/*_T3-replica.json).
# Re-correr este script escribiría results/<ID>.json (oficial); no hacerlo sin cambiar el destino.
import _t3 as t
import numpy as np
import pandas as pd
from harness.data import binance, evm_logs as ev

SUPPORT = "T3 (apoyo a T5)"
ID, TITLE = "K2-06", "Governance Proposal Pass-to-Execute Window (Compound, Uniswap)"
LO, HI = 6_082_000, 23_000_000
GOVS = [("COMP", "0xc0dA01a04C3f3E0be433606045bB7017A7323E38", 9_600_000, 12_300_000),
        ("COMP", "0xc0Da02939E1441F497fd74F78cE7Decb17B66529", 12_200_000, HI),
        ("UNI", "0x408ED6354d4973f66138C91495F2f2FCbd8724C3", 13_100_000, HI)]
QUEUED = "0x9a2e42fd6722813d69113e7d0079d3d940171428df7373df9c7f7617cfda2892"
CREATED = "0x7d84a6263ae0d98d3329bd7b46bb4e8d6f98cd35a7adb45c274c8b7fd5ebd5e0"
w = lambda d, i: int(d[2 + 64 * i: 2 + 64 * (i + 1)], 16)  # noqa: E731
passed, failed, qn, cn = [], [], 0, 0
for tok, addr, lo, hi in GOVS:
    q = ev.get_logs(addr, QUEUED, lo, hi)
    c = ev.get_logs(addr, CREATED, lo, hi)
    qn += len(q); cn += len(c)
    q["ts"] = ev.block_times(q["block"], LO, HI) if len(q) else []
    qids = set(q["data"].map(lambda d: w(d, 0))) if len(q) else set()
    for _, r in q.iterrows():
        passed.append({"key": tok, "avail": r["ts"]})
    if len(c):
        c["pid"] = c["data"].map(lambda d: w(d, 0))
        c["end_block"] = c["data"].map(lambda d: w(d, 7))
        nq = c[~c["pid"].isin(qids)]
        nq_ts = ev.block_times(nq["end_block"].clip(upper=HI), LO, HI)  # fin de la votación (aprox.: endBlock)
        failed += [{"key": tok, "avail": a} for a in nq_ts]
passed, failed = pd.DataFrame(passed), pd.DataFrame(failed)
bench = t.btc("1d")
px = {tk: binance.klines(f"{tk}USDT", "1d", "spot")["close"] for tk in ("COMP", "UNI")}
ok = lambda df: df[df["avail"] < px["COMP"].index[-1] - pd.Timedelta("20D")]  # noqa: E731
passed, failed = ok(passed), ok(failed)
v1 = t.pooled_event(passed, px, bench, 3, 1, seed=1)
variants = [
    {"name": "passed_0_3d", "primary": True, "description": "token/BTC [Queued,+3d] (+1)", "result": v1},
    {"name": "passed_0_1d", "description": "[Queued,+1d]", "result": t.pooled_event(passed, px, bench, 1, 1, seed=2)},
    {"name": "failed_0_3d", "description": "control: fin de votación de propuestas que no pasaron [0,+3d]", "result": t.pooled_event(failed, px, bench, 3, 1, seed=3)},
    {"name": "passed_m2_plus1d", "description": "DIAGNÓSTICO [−2d,+1d] alrededor de Queued (no operable)", "result": t.pooled_event(passed, px, bench, 3, 1, seed=4, start_days=-2)},
]
# diferencia aprobadas - fallidas (permutación de etiquetas)
a = v1["_events"]["car"].to_numpy()
fb = variants[2]["result"].get("_events")
diff_txt = "n/d"
if fb is not None and len(fb) >= 8:
    f = fb["car"].to_numpy(); obs = a.mean() - f.mean(); pool = np.r_[a, f]; rng = np.random.default_rng(3); cnt = 0
    for _ in range(10000):
        pm = rng.permutation(pool); cnt += abs(pm[:len(a)].mean() - pm[len(a):].mean()) >= abs(obs) - 1e-15
    diff_txt = f"aprobadas {a.mean():+.4f} (n={len(a)}) vs fallidas {f.mean():+.4f} (n={len(f)}); diferencia {obs:+.4f}, p perm={(1 + cnt) / 10001:.3f}"
t.finalize(ID, TITLE, variants, [
    {"name": "RPC público de archivo: eventos ProposalQueued/Created de Governor Compound y Uniswap", "url": "https://rpc.mevblocker.io", "range": f"{passed['avail'].min():%Y-%m-%d}..{passed['avail'].max():%Y-%m-%d} ({qn} Queued, {cn} Created)"},
    t.src(t.SRC_BINANCE, bench)],
    notes=(f"{len(passed)} aprobadas y {len(failed)} fallidas con ventana disponible. Diferencia aprobadas−fallidas: {diff_txt}. Costo 2 patas (token/BTC). "
           "Sin segmentación económica vs cosmética; Aave no incluido; sesgo de supervivencia: solo COMP y UNI (tokens vivos)."),
    tester=SUPPORT)
