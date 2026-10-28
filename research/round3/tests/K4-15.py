"""K4-15 — Cross-Chain Stablecoin Mint/Burn Imbalance (Circle CCTP v1, Ethereum <-> L2).

Ficha: docs/research/round3/k4-defi-lag.md §K4-15.
Diseño fijado ANTES de mirar resultados:
- Datos (todo L1, eth_getLogs): TokenMessenger.DepositForBurn (USDC quemado en Ethereum con destino al dominio d)
  y MessageTransmitter.MessageReceived (mensajes CCTP que llegan a Ethereum; el monto USDC está en el burn message:
  bytes 68..100 del messageBody; sourceDomain en el evento). Net-flow hacia el dominio d = Σ burns L1->d - Σ mints d->L1.
  Dominios: 2 = Optimism, 3 = Arbitrum, 6 = Base. Se conoce en el bloque del evento.
- Señal primaria: net-flow USDC 24h a (OP+ARB+BASE), normalizado por el volumen bruto 30d, z-score 30d (de series horarias).
- Objetivo: canasta (OP, ARB) menos BTC spot 1d. expected_sign=+1. Horizontes 1D,2D,3D; primario 2D.
- Controles: net-flow canónico de ETH (K4-12: Δ saldo escrows 24h) + vol realizada (ficha: aislar el canal stable).
- Regla P&L: z>1 long canasta-BTC hold 2D.
- Variantes (3): agregado L2 [primaria]; solo Arbitrum vs ARB-BTC; solo Optimism vs OP-BTC.
- Limitación: solo CCTP v1 con dominio L1 (no cuenta flujos L2<->L2 ni USDT/bridges de terceros).
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from harness import battery, verdict  # noqa: E402
from harness.data import binance, chain  # noqa: E402

ID, TITLE = "K4-15", "Cross-Chain Stablecoin Mint/Burn Imbalance (CCTP)"
TM = "0xBd3fa81B58Ba92a82136038B25aDec7066af3155"
MT = "0x0a992d191DEeC32aFe36203Ad87D7d289a738F81"
T_BURN = chain.topic("DepositForBurn(uint64,address,uint256,address,bytes32,uint32,bytes32,bytes32)")
T_MSG = chain.topic("MessageReceived(address,uint32,uint64,bytes32,bytes)")
FIRST = 17_000_000
b = chain.get_logs(TM, T_BURN, FIRST, None, "cctp_depositforburn")
m = chain.get_logs(MT, T_MSG, FIRST, None, "cctp_messagereceived")
wb = b["data"].map(chain.hex_words)
b["amt"] = wb.map(lambda x: x[0]) / 1e6          # data: amount, mintRecipient, destinationDomain, destTokenMessenger, destCaller
b["dom"] = wb.map(lambda x: x[2])
b["ts"] = chain.block_ts(b["block"]).array
# MessageReceived data: sourceDomain(uint32), sender(bytes32), offset(bytes), len, body...
def parse_msg(d):
    h = d[2:]
    src = int(h[0:64], 16)
    ln = int(h[192:256], 16)
    body = h[256:256 + 2 * ln]
    amt = int(body[2 * 68:2 * 100], 16) / 1e6 if ln == 132 else 0.0  # burn message estándar: 4+32+32+32+32 bytes
    return src, amt
pm = m["data"].map(parse_msg)
m["dom"] = pm.map(lambda x: x[0]); m["amt"] = pm.map(lambda x: x[1])
m["ts"] = chain.block_ts(m["block"]).array
b = b.dropna(subset=["ts"]).set_index("ts").sort_index(); m = m.dropna(subset=["ts"]).set_index("ts").sort_index()
b = b[(b["amt"] > 0) & (b["amt"] < 5e8)]; m = m[(m["amt"] > 0) & (m["amt"] < 5e8)]  # descarta mensajes no estándar / monto absurdo
idx = pd.date_range(pd.Timestamp("2023-06-01", tz="UTC"), min(b.index[-1], m.index[-1]).floor("h"), freq="1h")


def net(doms):
    o = b[b.dom.isin(doms)]["amt"].resample("1h", label="right", closed="right").sum().reindex(idx, fill_value=0.0)
    i = m[m.dom.isin(doms)]["amt"].resample("1h", label="right", closed="right").sum().reindex(idx, fill_value=0.0)
    return (o - i), (o + i)


def zsig(doms):
    nf, gr = net(doms)
    s = nf.rolling(24).sum() / (gr.rolling(720).sum() / 30 + 1)
    return ((s - s.rolling(720).mean()) / s.rolling(720).std()).dropna()


bal = {k: chain.eth_balance_series(k, v) for k, v in chain.L1_BRIDGES.items()}
eth_flow = sum(bal.values()).diff(4)
basket = chain.alt_minus_btc("1d", ["OPUSDT", "ARBUSDT"])
arb_btc = chain.alt_minus_btc("1d", ["ARBUSDT"])["2023-03-25":]
op_btc = chain.alt_minus_btc("1d", ["OPUSDT"])
rule = lambda s: np.where(s > 1, 1.0, 0.0)  # noqa: E731
common = dict(horizons=["1D", "2D", "3D"], primary="2D", expected_sign=1, controls={"canon_eth_flow": eth_flow}, n_perm=3000)
variants = [
    {"name": "agg_l2", "primary": True, "description": "net-flow USDC 24h a OP+ARB+BASE, z30; z>1 long canasta-BTC hold 2D",
     "result": battery.continuous(zsig([2, 3, 6]), close=basket, rule=rule, hold="2D", cost_rt=0.0016, **common)},
    {"name": "arb_only", "description": "dominio 3 vs ARB-BTC", "result": battery.continuous(zsig([3]), close=arb_btc, **common)},
    {"name": "op_only", "description": "dominio 2 vs OP-BTC", "result": battery.continuous(zsig([2]), close=op_btc, **common)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
tot_b = b.groupby("dom")["amt"].sum().round(0).to_dict(); tot_m = m.groupby("dom")["amt"].sum().round(0).to_dict()
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T4", data_sources=[
    {"name": "Circle CCTP v1 TokenMessenger DepositForBurn + MessageTransmitter MessageReceived en Ethereum (eth_getLogs RPC público)",
     "url": "https://developers.circle.com/cctp/references/technical-guide", "range": f"{idx[0]:%Y-%m-%d}..{idx[-1]:%Y-%m-%d}"},
    {"name": "Binance spot OPUSDT/ARBUSDT/BTCUSDT 1d", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/", "range": f"{basket.index[0]:%Y-%m-%d}..{basket.index[-1]:%Y-%m-%d}"}],
    notes=f"P&L con cost_rt=0.16 % (canasta vs BTC, dos patas). USDC quemado en L1 por dominio destino (USDC): {tot_b}; recibido en L1 por dominio origen: {tot_m}. Control: net-flow canónico ETH (K4-12).")
print(doc["verdict"], doc["verdict_reasons"])
