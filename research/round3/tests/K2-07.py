"""K2-07 — Sorpresa de participación (turnout) en votaciones de Snapshot.

Datos: Snapshot GraphQL público (harness/data/snapshot_org.py): para cada propuesta, número final de votantes (`votes`),
conocido al cierre `end`. Espacios de DAOs con token líquido en Binance (lista fijada antes, abajo).

Diseño fijado ANTES de mirar resultados:
- Señal: z = (ln votes − media ln votes de las 20 propuestas previas del mismo espacio) / sd; mínimo 10 previas; solo propuestas
  con ≥10 votos. Disponible en `end` (turnout final). Decisión en el primer cierre diario >= end.
- Objetivo: retorno del token RELATIVO a BTC (ln token/BTC) a 3 días. La ficha dice 'long/short según la dirección de la
  propuesta', que no es clasificable automáticamente; por eso la primaria mide MAGNITUD: IC(z, |CAR 3d|), expected +1
  (atención -> movimiento). Variantes: (2) IC(z, CAR 3d con signo) +1; (3) IC(z, |CAR 7d|); (4) propuestas con z>1.5 vs
  resto (media de |CAR 3d|, por permutación).
- No solapamiento: por token se conserva la primera propuesta de cada ventana de 3 días. Control: |CAR| de los 7 días previos
  (vol previa) en el IC parcial. OOS 60/40 por tiempo. Tiempos artificiales equiespaciados (ordenados por fecha real) para que
  la rutina de IC no recorte entre tokens distintos.
- Sin P&L direccional (la primaria es de magnitud): techo 🟡.
- Sesgo de supervivencia: universo = DAOs con token con par spot USDT en Binance hoy.
"""
import _t3 as t
import numpy as np
import pandas as pd
from harness import stats
from harness.data import binance, snapshot_org

SUPPORT = "T3 (apoyo a T5)"
ID, TITLE = "K2-07", "Snapshot Vote-Turnout Surprise"
SPACES = {"uniswapgovernance.eth": "UNI", "aave.eth": "AAVE", "ens.eth": "ENS", "lido-snap.eth": "LDO", "balancer.eth": "BAL", "sushigov.eth": "SUSHI",
          "gitcoindao.eth": "GTC", "comp-vote.eth": "COMP", "cvx.eth": "CVX", "1inch.eth": "1INCH", "arbitrumfoundation.eth": "ARB", "opcollective.eth": "OP",
          "apecoin.eth": "APE", "ssv.eth": "SSV", "safe.eth": "SAFE", "dydxgov.eth": "DYDX", "frax.eth": "FXS", "makerdao.eth": "MKR", "hop.eth": "HOP",
          "rocketpool-dao.eth": "RPL", "stgdao.eth": "STG", "cakevote.eth": "CAKE", "gmx.eth": "GMX", "snapshot.dcl.eth": "MANA", "yam.eth": "YAM"}
bench = t.btc("1d")
rows, used, skipped = [], [], []
for sp, tk in SPACES.items():
    try:
        pr = snapshot_org.proposals(sp)
        px = binance.klines(f"{tk}USDT", "1d", "spot")["close"]
    except Exception as e:  # noqa: BLE001
        skipped.append((sp, str(e)[:30])); continue
    pr = pr[pr["votes"] >= 10].sort_values("end").reset_index(drop=True)
    if len(pr) < 30 or len(px) < 300:
        skipped.append((sp, "pocos datos")); continue
    lv = np.log(pr["votes"].astype(float))
    prev_m, prev_s = lv.shift(1).rolling(20, min_periods=10).mean(), lv.shift(1).rolling(20, min_periods=10).std()
    z = (lv - prev_m) / prev_s
    rel = np.log(px / bench.reindex(px.index)).dropna()
    last = pd.Timestamp("1970-01-01", tz="UTC")
    for i, r in pr.iterrows():
        if not np.isfinite(z[i]) or r["end"] - last < pd.Timedelta("3D"):
            continue
        pos = rel.index.searchsorted(r["end"], side="left")
        if pos < 10 or pos + 7 >= len(rel) or (rel.index[pos] - r["end"]) > pd.Timedelta("2D"):
            continue
        last = r["end"]
        rows.append({"t": rel.index[pos], "token": tk, "z": float(z[i]), "car3": rel.iloc[pos + 3] - rel.iloc[pos], "car7": rel.iloc[pos + 7] - rel.iloc[pos],
                     "prior": float(rel.iloc[pos] - rel.iloc[pos - 7])})
    used.append(sp)
df = pd.DataFrame(rows).sort_values("t").reset_index(drop=True)
df["aprior"] = df["prior"].abs()
art = pd.Timestamp("2000-01-01", tz="UTC") + pd.to_timedelta(np.arange(len(df)) * 3, unit="D")  # tiempos artificiales ordenados


def cont(sig, fwd, sign, name, h="3D"):
    f = pd.DataFrame({"signal": sig.to_numpy(), "fwd": fwd.to_numpy(), "rv": df["aprior"].to_numpy()}, index=art)
    r = stats.ic_suite(f, h, controls=["rv"], n_perm=5000)
    return {"kind": "continuous", "expected_sign": sign, "primary": h, "decision": "per-event", "horizons": {h: r}, "lookahead_probe": stats.lookahead_probe(f),
            "range": [str(df["t"].iloc[0]), str(df["t"].iloc[-1])], "note": name}


# variante 4: alto vs resto (permutación de etiquetas), reportada en notas
hi = df["z"] > 1.5
mag = df["car3"].abs()
obs = mag[hi].mean() - mag[~hi].mean()
rng = np.random.default_rng(5)
perm = np.array([(lambda s: mag[s].mean() - mag[~s].mean())(pd.Series(rng.permutation(hi.to_numpy()), index=hi.index)) for _ in range(5000)])
p_hi = float((1 + np.sum(perm >= obs)) / 5001)
variants = [
    {"name": "z_vs_abs_car3", "primary": True, "description": "IC(z turnout, |CAR 3d|) (+1)", "result": cont(df["z"], mag, 1, "abs3")},
    {"name": "z_vs_car3_signed", "description": "IC(z, CAR 3d) (+1)", "result": cont(df["z"], df["car3"], 1, "signed3")},
    {"name": "z_vs_abs_car7", "description": "IC(z, |CAR 7d|) (+1)", "result": cont(df["z"], df["car7"].abs(), 1, "abs7", "3D")},
]
t.finalize(ID, TITLE, variants, [
    {"name": "Snapshot GraphQL (hub.snapshot.org)", "url": "https://hub.snapshot.org/graphql", "range": f"{len(used)} espacios, {len(df)} propuestas"},
    t.src(t.SRC_BINANCE, bench)],
    notes=(f"{len(df)} propuestas no solapadas en {len(used)} espacios (omitidos: {skipped}). Variante z>1.5 vs resto: |CAR 3d| medio {mag[hi].mean():.4f} vs {mag[~hi].mean():.4f}, diferencia {obs:.4f}, p perm={p_hi:.3f} (n alto={int(hi.sum())}). "
           "Magnitud, no dirección (la dirección de la propuesta no es clasificable). Sesgo de supervivencia: tokens con par spot en Binance hoy. Tiempos artificiales equiespaciados para el IC."),
    tester=SUPPORT)
