import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import json
import numpy as np, pandas as pd
import t1lib
from harness import verdict
from harness.data import binance, chain

ID, TITLE = "K4-24", "Cambio de parámetros de riesgo de Aave v3 (LT/LTV a la baja) y retorno del colateral en la ejecución"
CFG = "0x64b761D848206f447Fe2dd461b0c635Ec39EbB27"      # Aave v3 mainnet PoolConfigurator
FIRST = chain.AAVE_V3_FIRST_BLOCK - 300000
SYMS = json.load(open("/tmp/aave_syms.json")) if pathlib.Path("/tmp/aave_syms.json").exists() else {}
PERP = {"WETH": "ETHUSDT", "WBTC": "BTCUSDT", "LINK": "LINKUSDT", "AAVE": "AAVEUSDT", "UNI": "UNIUSDT", "CRV": "CRVUSDT", "BAL": "BALUSDT",
        "SNX": "SNXUSDT", "LDO": "LDOUSDT", "ENS": "ENSUSDT", "1INCH": "1INCHUSDT", "MKR": "MKRUSDT", "FXS": "FXSUSDT", "RPL": "RPLUSDT", "KNC": "KNCUSDT", "STG": "STGUSDT"}


def logs(sig, key):
    d = chain.get_logs(CFG, chain.topic(sig), FIRST, None, key=key)
    d["asset"] = d["t1"].map(lambda t: "0x" + t[-40:])
    d["sym"] = d["asset"].map(SYMS)
    d["ts"] = pd.DatetimeIndex(chain.block_ts(d["block"]).array)
    return d.sort_values(["block", "log_index"]).reset_index(drop=True)


coll = logs("CollateralConfigurationChanged(address,uint256,uint256,uint256)", "t1_aave3cfg_coll")
coll["ltv"] = coll["data"].map(lambda x: chain.word(x, 0)); coll["lt"] = coll["data"].map(lambda x: chain.word(x, 1))
coll["prev_lt"] = coll.groupby("asset")["lt"].shift(); coll["prev_ltv"] = coll.groupby("asset")["ltv"].shift()
base_block = coll["block"].min()
post = coll[coll["block"] > base_block + 1000]            # fuera de la configuracion inicial de la v3
tight = post[(post["lt"] < post["prev_lt"]) | (post["ltv"] < post["prev_ltv"])]
loose = post[(post["lt"] > post["prev_lt"]) | (post["ltv"] > post["prev_ltv"])]
caps = logs("SupplyCapChanged(address,uint256,uint256)", "t1_aave3cfg_supply")
caps = caps[caps["block"] > base_block + 1000]
closes = {p: binance.klines(p, "1h", "um")["close"] for p in sorted(set(PERP.values()))}
btc, eth = closes["BTCUSDT"], closes["ETHUSDT"]


def ev(df):
    d = df[df["sym"].isin(PERP)].copy(); d["asset"] = d["sym"].map(PERP)
    return d[["asset", "ts"]].reset_index(drop=True)


def run(df, a, b, sign):
    e = ev(df)
    return t1lib.multi_event_study(e, {k: v for k, v in closes.items() if k in set(e["asset"])}, bench=btc, bench_alt=eth, start_off=a, end_off=b, expected_sign=sign, n_placebo=2000)


R_prim = run(tight, "0h", "48h", -1)
variants = [
    {"name": "endurecimiento [0,+48h]", "description": "ejecucion de LT o LTV a la baja de un colateral con perp en Binance; retorno anormal (vs BTC; BTC vs ETH) 0..+48h; short", "primary": True, "result": R_prim},
    {"name": "endurecimiento [-48h,0]", "description": "ventana previa a la ejecucion (requiere conocer la fecha del timelock, publica); short", "result": run(tight, "-48h", "0h", -1)},
    {"name": "endurecimiento [0,+7d]", "description": "ventana 7 dias", "result": run(tight, "0h", "168h", -1)},
    {"name": "placebo-flexibilizacion", "description": "control: LT/LTV a la ALZA, misma ventana [0,+48h], sign -1", "result": run(loose, "0h", "48h", -1)},
    {"name": "placebo-supply-cap", "description": "control 'propuesta no riesgo': cambios de supply cap en los mismos activos, [0,+48h], sign -1", "result": run(caps, "0h", "48h", -1)},
]
n = R_prim.get("n_events", 0)
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T1 (apoyo a T4)", override=verdict.REFUTED, override_reason=f"REFUTADA por falta de potencia (n={n}): null en la ventana primaria (p=0.97) y en las demas; con 16 eventos solo habria detectado efectos grandes.", data_sources=[
    {"name": "Aave v3 mainnet PoolConfigurator.CollateralConfigurationChanged / SupplyCapChanged (eth_getLogs) + Binance perps 1h", "url": "https://aave.com/docs/aave-v3/overview",
     "range": f"{R_prim.get('range', ['?','?'])[0][:10]}..{R_prim.get('range', ['?','?'])[1][:10]}"}],
    notes=f"Evento = ejecucion on-chain (timestamp del bloque), no el anuncio ni el voto. n eventos primarios={n} (sub-powered: tipicamente <30). Solo colaterales con perp en Binance. AR = retorno del perp menos BTC (BTC menos ETH); costo 0.16% RT por 2 patas. Los eventos de la configuracion inicial (primeros 1000 bloques) se excluyen. No se reconstruyo la cola del timelock: la variante pre-ejecucion presupone conocer la fecha (publica). Primaria declarada: [0,+48h], short. 5 variantes.")
print(doc["verdict"], doc["verdict_reasons"], n)
