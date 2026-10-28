import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import json
import numpy as np, pandas as pd
import t1lib
from harness import verdict
from harness.data import binance, chain

ID, TITLE = "K4-25", "Onboarding de colateral en Aave v3 (ReserveInitialized) y retorno del activo listado"
CFG = "0x64b761D848206f447Fe2dd461b0c635Ec39EbB27"
FIRST = chain.AAVE_V3_FIRST_BLOCK - 300000
SYMS = json.load(open("/tmp/aave_syms.json")) if pathlib.Path("/tmp/aave_syms.json").exists() else {}
PERP = {"WETH": "ETHUSDT", "WBTC": "BTCUSDT", "LINK": "LINKUSDT", "AAVE": "AAVEUSDT", "UNI": "UNIUSDT", "CRV": "CRVUSDT", "BAL": "BALUSDT",
        "SNX": "SNXUSDT", "LDO": "LDOUSDT", "ENS": "ENSUSDT", "1INCH": "1INCHUSDT", "MKR": "MKRUSDT", "FXS": "FXSUSDT", "RPL": "RPLUSDT", "KNC": "KNCUSDT", "STG": "STGUSDT"}
d = chain.get_logs(CFG, chain.topic("ReserveInitialized(address,address,address,address,address)"), FIRST, None, key="t1_aave3cfg_init")
d["asset"] = d["t1"].map(lambda t: "0x" + t[-40:]); d["sym"] = d["asset"].map(SYMS)
d["ts"] = pd.DatetimeIndex(chain.block_ts(d["block"]).array)
init_block = d["block"].min()
later = d[d["block"] > init_block + 1000]                      # excluye el lote inicial del lanzamiento (2023-01)
initial = d[d["block"] <= init_block + 1000]
closes = {p: binance.klines(p, "1h", "um")["close"] for p in sorted(set(PERP.values()))}
btc, eth = closes["BTCUSDT"], closes["ETHUSDT"]


def ev(df):
    x = df[df["sym"].isin(PERP)].copy(); x["asset"] = x["sym"].map(PERP)
    return x[["asset", "ts"]].reset_index(drop=True)


def run(df, a, b, sign=1):
    e = ev(df)
    return t1lib.multi_event_study(e, {k: v for k, v in closes.items() if k in set(e["asset"])}, bench=btc, bench_alt=eth, start_off=a, end_off=b, expected_sign=sign, n_placebo=2000)


R = run(later, "0h", "168h")
variants = [
    {"name": "listados posteriores [0,+7d]", "description": "ReserveInitialized (post lote inicial) de activos con perp en Binance; retorno anormal 0..+7d vs BTC; long", "primary": True, "result": R},
    {"name": "listados posteriores [0,+24h]", "description": "ventana 24h", "result": run(later, "0h", "24h")},
    {"name": "lote inicial [0,+7d]", "description": "los listados del lanzamiento de la v3 (2023-01); eventos agrupados el mismo dia, no independientes", "result": run(initial, "0h", "168h")},
    {"name": "listados posteriores [-7d,0]", "description": "ventana previa (la propuesta es publica antes); long", "result": run(later, "-168h", "0h")},
]
n = R.get("n_events", 0)
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T1 (apoyo a T4)", override=verdict.REFUTED if n < 30 else None,
    override_reason=(f"REFUTADA por falta de potencia (n={n}): sin efecto detectable; con tan pocos eventos solo se veria un efecto grande." if n < 30 else None),
    data_sources=[{"name": "Aave v3 mainnet PoolConfigurator.ReserveInitialized (eth_getLogs) + Binance perps 1h", "url": "https://aave.com/docs/aave-v3/concepts/liquidity-pool", "range": f"{R.get('range', ['?','?'])[0][:10]}..{R.get('range', ['?','?'])[1][:10]}"}],
    notes=f"Solo listados de Aave v3 mainnet (v2 y otras redes no); evento = ejecucion on-chain. n posterior al lote inicial={n}; el lote inicial (~20 activos el mismo dia) cuenta como una sola fecha y se reporta aparte. Activos con perp en Binance unicamente; LSTs/RWA/PT sin perp se omiten. AR vs BTC (BTC vs ETH). Costo 0.16% RT. Primaria declarada: [0,+7d], long. 4 variantes.")
print(doc["verdict"], doc["verdict_reasons"], n)
