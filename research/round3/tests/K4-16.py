"""K4-16 — Sequencer-Downtime Dislocation (Arbitrum One, Chainlink L2 Sequencer Uptime Feed).

Ficha: docs/research/round3/k4-defi-lag.md §K4-16 (parte sub-minuto => research-only; se testea a 1 h).
Diseño fijado ANTES de mirar resultados:
- Datos: AnswerUpdated del aggregator del feed 'Arbitrum Sequencer Uptime' (proxy 0xFdB6...7D, aggregator 0xc130...8428) vía eth_getLogs en el RPC
  público de Arbitrum (rangos de 9.9 M bloques; contrato disperso). answer 1 = sequencer caído, 0 = recuperado. Episodio = par (caído, recuperado).
  Se conoce al ser publicada la actualización (updatedAt).
- HALLAZGO PREVIO (antes de testear): el feed solo registra caídas de <= ~10 min (la caída de ~78 min de dic-2023 no figura como tal); el
  diseño a 1 h con duración >= 30 min dio n=0. Se rediseña, ANTES de ver retornos, con velas de 1 minuto y todos los episodios del feed.
- Eventos: recuperaciones de todos los episodios (ya sin filtro de duración). Dirección s = signo del retorno ETHUSDT spot (1m) entre la caída y la recuperación
  (conocido en la recuperación); mecanismo: tras reabrir, continuación del movimiento global perdido => retorno posterior en la dirección s.
  Se construye un precio direccional (los retornos de la ventana post-evento se multiplican por s) y se usa expected_sign=+1.
- Ventana [0, +30 min] tras la recuperación. Placebo por régimen+hora (minuto), retornos sin orientar. Objetivo ETH spot 1m (ARB no cubre 2022).
- Variantes (2): ventana [0,30m] [primaria]; ventana [0,2h].
- SUB-POWERED y research_only=True.
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import requests  # noqa: E402
from harness import battery, verdict  # noqa: E402
from harness.cache import cached_frame  # noqa: E402
from harness.data import binance, chain  # noqa: E402

ID, TITLE = "K4-16", "Sequencer-Downtime Dislocation (Arbitrum)"
U = "https://arb1.arbitrum.io/rpc"
AGG = "0xc1303bbbaf172c55848d3cb91606d8e27ff38428"
TA = chain.topic("AnswerUpdated(int256,uint256,uint256)")


def fetch():
    rows = []
    for s in range(0, 560_000_000, 9_900_000):
        r = chain.rpc("eth_getLogs", [{"address": AGG, "topics": [TA], "fromBlock": hex(s), "toBlock": hex(s + 9_899_999)}], [U])
        rows += [(int(l["blockNumber"], 16), chain.signed(int(l["topics"][1], 16)), int(l["data"], 16)) for l in r]
    return pd.DataFrame(rows, columns=["block", "status", "updated_at"])
ev = cached_frame("arb_seq_uptime", "answerupdated_v1", fetch, ttl=86400, meta={"url": "eth_getLogs " + U + " " + AGG})
ev["ts"] = pd.to_datetime(ev["updated_at"], unit="s", utc=True)
ev = ev.sort_values("ts")
ev = ev[ev.ts >= "2022-10-01"]  # Nitro
eps, down = [], None
for _, r in ev.iterrows():
    if r.status == 1 and down is None:
        down = r.ts
    elif r.status == 0 and down is not None:
        eps.append((down, r.ts)); down = None
eps = pd.DataFrame(eps, columns=["down", "up"]); eps["dur"] = eps["up"] - eps["down"]
print(eps)
px = binance.klines("ETHUSDT", "1m", "spot", start="2022-09-01")["close"]
eps = eps[eps.up > px.index[0] + pd.Timedelta("7D")].copy()
lp = np.log(px)
eps["s"] = [np.sign(lp.asof(r.up) - lp.asof(r.down)) or 1.0 for r in eps.itertuples()]


def directional_close(win_h):  # minutos
    r = lp.diff().fillna(0.0).copy()
    for e in eps.itertuples():
        t0 = e.up.ceil("min")
        m = (r.index > t0) & (r.index <= t0 + pd.Timedelta(minutes=win_h))
        r[m] = r[m] * e.s
    return np.exp(r.cumsum())


evs = pd.DatetimeIndex(eps["up"].dt.ceil("min"))
variants = [
    {"name": "dir_0_30m", "primary": True, "description": f"CAR direccional [0,30m] tras recuperación (n={len(evs)})",
     "result": battery.event(directional_close(30), evs, "0min", "30min", expected_sign=1, n_placebo=3000, vol_window=1440)},
    {"name": "dir_0_2h", "description": "ventana [0,2h]", "result": battery.event(directional_close(120), evs, "0min", "120min", expected_sign=1, n_placebo=3000, vol_window=1440)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T4", research_only=True, data_sources=[
    {"name": "Chainlink Arbitrum Sequencer Uptime Feed AnswerUpdated (eth_getLogs RPC público Arbitrum)", "url": "https://docs.chain.link/data-feeds/l2-sequencer-feeds",
     "range": f"{ev.ts.iloc[0]:%Y-%m-%d}..{ev.ts.iloc[-1]:%Y-%m-%d} ({len(eps)} episodios >=30 min)"},
    {"name": "Binance spot ETHUSDT 1m", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/ETHUSDT/1m/", "range": f"{px.index[0]:%Y-%m-%d}..{px.index[-1]:%Y-%m-%d}"}],
    notes=f"SUB-POWERED y RESEARCH-ONLY. Episodios: {[(str(a.date()), str(d)) for a, d in zip(eps.down, eps.dur)]}. Solo Arbitrum (OP y Base requieren RPC L2 con rangos de 10 k bloques).")
print(doc["verdict"], doc["verdict_auto"], doc["verdict_reasons"])
