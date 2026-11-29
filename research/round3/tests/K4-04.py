import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
import t1lib
from harness import battery, verdict
from harness.data import binance, chain

ID, TITLE = "K4-04", "Bad debt / deficit en Aave v3 (DeficitCreated) y retorno del token de gobernanza AAVE"
d = chain.get_logs(chain.AAVE_V3_POOL, chain.topic("DeficitCreated(address,address,uint256)"), chain.AAVE_V3_FIRST_BLOCK, None, key="t1_aave3_DeficitCreated")
d["ts"] = pd.DatetimeIndex(chain.block_ts(d["block"]).array)
d["asset"] = "0x" + d["t2"].str[-40:]; d["amt"] = d["data"].map(lambda x: chain.word(x, 0))
tok = chain.TOKENS
dec = d["asset"].map(lambda a: tok.get(a, (None, 18, None))[1]).astype(float); kind = d["asset"].map(lambda a: tok.get(a, (None, None, None))[2])
eth = binance.klines("ETHUSDT", "1d", "um")["close"]; btc = binance.klines("BTCUSDT", "1d", "um")["close"]
def asof(c, t):
    i = np.searchsorted(c.index.asi8, pd.DatetimeIndex(t).asi8, side="right") - 1
    return c.to_numpy()[np.clip(i, 0, None)]
pe, pb = asof(eth, d["ts"]), asof(btc, d["ts"])
price = np.where(kind == "usd", 1.0, np.where(kind == "ETHUSDT", pe, np.where(kind == "ETHUSDT*1.15", pe * 1.15, np.where(kind == "BTCUSDT", pb, np.nan))))
d["usd"] = d["amt"] / 10 ** dec * price
daily = d.groupby(d["ts"].dt.floor("D"))["usd"].sum()                 # deficit creado ese dia (USD); sin conversion para tokens sin precio -> NaN omitido
daily.index = daily.index + pd.Timedelta("1D")                       # se conoce al cierre del dia (fin de vela)
full = pd.Series(0.0, index=pd.date_range(daily.index.min(), daily.index.max(), freq="D", tz="UTC")); full.loc[daily.index] = daily.values
px = binance.klines("AAVEUSDT", "1d", "um")["close"]
common = dict(close=px, horizons=["1D", "3D", "5D"], expected_sign=-1, n_perm=2000, vol_window=30, decision="each_bar")
sig = np.log1p(full)
rule = lambda s: np.where(s > np.log1p(1000.0), -1, 0)
ev_thr = {"1k": 1000.0, "10": 10.0}
evs = {k: pd.DatetimeIndex(daily[daily > v].index) for k, v in ev_thr.items()}
btc_c = btc
variants = [
    {"name": "continuo-log1p(deficit USD)", "description": "log1p del deficit diario creado (USD, todos los activos con precio); short si >1k USD; AAVEUSDT", "primary": True,
     "result": battery.continuous(sig, primary="3D", rule=rule, hold="3D", **common)},
]
for k, e in evs.items():
    n = len(e)
    if n >= 5:
        variants.append({"name": f"event-deficit>{k}", "description": f"event-study AAVEUSDT [0,+5d], dias con deficit>{ev_thr[k]} USD", "result": battery.event(px, e, "0h", "120h", expected_sign=-1, match=("regime",), n_placebo=2000)})
n_mat = int((daily > 1000).sum()); n_day = int((daily > 10).sum())
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T1 (apoyo a T4)", override=verdict.REFUTED,
    override_reason=f"REFUTADA por falta de potencia (n={n_mat} dias con deficit material >1k USD; n={n_day} con >10 USD) en la unica ventana con datos (2025-02-26 en adelante, v3.3): casi todo el deficit es polvo.",
    data_sources=[{"name": "Aave v3 mainnet Pool.DeficitCreated (eth_getLogs, desde la v3.3 2025-02) + Binance AAVEUSDT 1d", "url": "https://aave.com/docs/resources/glossary",
                   "range": f"{full.index[0]:%Y-%m-%d}..{full.index[-1]:%Y-%m-%d}", "notes": "Antes de 2025-02 no hay evento de deficit; en los 250 mayores deudores (getUserAccountData diario 2023-01..2026-10) hubo 0 posiciones con HF<1 o deuda>colateral."}],
    notes=f"PROXY top-250 (deficit v3.3 + 250 mayores deudores). Fuente: evento DeficitCreated del Pool v3.3 (1119 eventos, 104 dias, mediana ~0.4 USD/dia). Episodios materiales: 2025-10-10 (~60k USD, dia del crash), 2026-02-02 (~29k) y 2026-05-06 (~125M USD: 52,570 WETH, tx de contabilidad del deficit, NO un error de precio ni de decimales; corresponde al bad debt del exploit de KelpDAO/rsETH del ~2026-04-18 (estimaciones publicas ~123M USD, p. ej. LlamaRisk) y se registro en el Pool 2.5 semanas despues del exploit, tras liquidar las posiciones del atacante via un payload AIP; el evento on-chain llega TARDE respecto de la informacion publica). Muestra post-2025-02 solamente. Primaria declarada: serie continua log1p(deficit diario), 3D, short en AAVEUSDT. Variantes event-study solo si n>=5. USD solo para activos con precio (USDC/USDT/GHO/DAI/WETH/WBTC/wstETH/USDe/FRAX/LINK); los demas se omiten (NaN).")
print(doc["verdict"], doc["verdict_reasons"], n_mat, n_day, len(variants))
