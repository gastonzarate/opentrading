"""K4-14 — Bridge-Halt / Pause Risk-Off (OP Stack: SuperchainConfig / OptimismPortal Paused-Unpaused).

Ficha: docs/research/round3/k4-defi-lag.md §K4-14.
Diseño fijado ANTES de mirar resultados:
- Datos: eventos Paused/Unpaused de SuperchainConfig (0x9570...4a4C), OptimismPortal OP (0xbEb5...06Ed) y Base (0x4904...E97e), eth_getLogs
  desde el bloque 17 000 000 (RPC público). Arbitrum Bridge: 0 eventos de pausa en el período.
- Eventos de pausa (Paused*) -> expected -1 sobre OPUSDT spot 1h, ventana [0, 72h]. Despausas (Unpaused*) -> expected +1.
  Eventos del mismo contrato separados < 7 días se colapsan al primero.
- SUB-POWERED por construcción (decenas de eventos imposibles: son ~3 pausas reales); sirve como regla de riesgo, no como alpha estadístico.
- Variantes (2): pausas [0,72h] [primaria]; despausas [0,72h].
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import pandas as pd  # noqa: E402
from harness import battery, verdict  # noqa: E402
from harness.data import binance, chain  # noqa: E402

ID, TITLE = "K4-14", "Bridge-Halt / Pause Risk-Off"
ADDR = {"SuperchainConfig": "0x95703e0982140D16f8ebA6d158FccEde42f04a4C", "OPPortal": "0xbEb5Fc579115071764c7423A4f12eDde41f106Ed",
        "BasePortal": "0x49048044D57e1C92A77f79988d21Fa8fAF74E97e"}
P = [chain.topic("Paused(string)"), chain.topic("Paused(address)")]
U = [chain.topic("Unpaused()"), chain.topic("Unpaused(address)")]
rows = []
for n, a in ADDR.items():
    for kind, tps in (("pause", P), ("unpause", U)):
        for t in tps:
            lg = chain.get_logs(a, t, 17_000_000, None, f"k414_{n}_{kind}_{t[2:10]}")
            for _, r in lg.iterrows():
                rows.append((n, kind, r["block"]))
ev = pd.DataFrame(rows, columns=["contract", "kind", "block"]).drop_duplicates()
ev["ts"] = chain.block_ts(ev["block"]).array
ev = ev.sort_values("ts")
px = binance.klines("OPUSDT", "1h", "spot")["close"]


def collapse(df):
    out = []
    for n, g in df.groupby("contract"):
        last = None
        for t in g["ts"]:
            if last is None or t - last >= pd.Timedelta("7D"):
                out.append(t)
            last = t
    return pd.DatetimeIndex(sorted(out))


pa = collapse(ev[ev.kind == "pause"]); un = collapse(ev[ev.kind == "unpause"])
pa = pa[pa >= px.index[0] + pd.Timedelta("30D")]; un = un[un >= px.index[0] + pd.Timedelta("30D")]
print("pausas", list(pa), "despausas", list(un))
variants = [
    {"name": "pause_72h", "primary": True, "description": f"event-study pausas (n={len(pa)}) [0,72h], expected -1",
     "result": battery.event(px, pa, "0h", "72h", expected_sign=-1, n_placebo=3000)},
    {"name": "unpause_72h", "description": f"event-study despausas (n={len(un)}) [0,72h], expected +1",
     "result": battery.event(px, un, "0h", "72h", expected_sign=1, n_placebo=3000)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T4", override=verdict.REFUTED,
    override_reason="❌ REFUTADA por falta de potencia (n=4 pausas distintas de OP Stack: SuperchainConfig/OptimismPortal OP y Base, eth_getLogs Paused/Unpaused 2023-2026; n<5 impide la métrica primaria). No es evidencia contra el mecanismo.", data_sources=[
    {"name": "OP Stack SuperchainConfig/OptimismPortal (OP, Base) Paused/Unpaused (eth_getLogs RPC público)", "url": "https://docs.optimism.io/op-stack/fault-proofs/fp-security",
     "range": f"2023-05..2026-10 ({len(ev)} eventos brutos)"},
    {"name": "Binance spot OPUSDT 1h", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/OPUSDT/1h/", "range": f"{px.index[0]:%Y-%m-%d}..{px.index[-1]:%Y-%m-%d}"}],
    notes=f"REFUTADA por falta de potencia (n=4 pausas; n<5 impide la métrica primaria). No es evidencia contra el mecanismo. SUB-POWERED: {len(pa)} pausas y {len(un)} despausas distintas. Las pausas OP Stack observadas son sobre todo mantenimiento/upgrade coordinado, no incidentes.")
print(doc["verdict"], doc["verdict_reasons"])
