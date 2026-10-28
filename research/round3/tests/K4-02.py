"""K4-02 — Post-Liquidation Overshoot Reversion (Aave V3 LiquidationCall -> long ETH a 4-12 h).

Ficha: docs/research/round3/k4-defi-lag.md §K4-02.
Diseño fijado ANTES de mirar resultados:
- Datos: eth_getLogs LiquidationCall del pool Aave V3 mainnet (0x8787...4E2), desde el bloque 16 291 127 (ene-2023).
  USD de la deuda cubierta (stables a par; WETH/WBTC/wstETH/LINK por precio Binance 1h en el bloque).
  Cada evento se conoce en el timestamp de su bloque; se agrega por hora y se usa al CIERRE de la hora (available_at).
- Objetivo: ETHUSDT spot 1h. expected_sign=+1 (liquidación grande -> rebote).
- Primaria (continua): log1p(USD liquidado en la hora), z-score vs 30d previos de horas. Horizontes 4H,8H,12H; primario 8H.
  Controles: vol realizada + retorno de las 4h previas (ficha: separar del rebote genérico post-caída).
- Primaria (regla P&L): z>3 long ETH, hold 8H.
- Variantes: (1) z log1p USD 1h [primaria]; (2) suma USD de 3h (z); (3) event-study: horas con z>3 separadas >=12h, ventana [0,8h],
  placebo emparejado por régimen+hora; (4) event-study idem con z>4.
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from harness import battery, verdict  # noqa: E402
from harness.data import binance, chain  # noqa: E402

ID, TITLE = "K4-02", "Post-Liquidation Overshoot Reversion"
eth = binance.klines("ETHUSDT", "1h", "spot")["close"]
prices = {"ETHUSDT": eth, "BTCUSDT": binance.klines("BTCUSDT", "1h", "spot")["close"], "LINKUSDT": binance.klines("LINKUSDT", "1h", "spot")["close"]}
liq = chain.aave_liquidations()
liq["usd"] = chain.usd_value(liq, "debt_to_cover", "debt", prices)
cov = liq["usd"].notna().mean()
liq["usd"] = liq["usd"].fillna(0.0)
# hora que termina en t (available_at = t): eventos con ts en (t-1h, t]
h = liq["usd"].resample("1h", label="right", closed="right").sum()
h = h.reindex(pd.date_range(h.index[0], eth.index[-1], freq="1h", tz="UTC"), fill_value=0.0)
x = np.log1p(h)
z = (x - x.rolling(720).mean().shift(1)) / x.rolling(720).std().shift(1)
z3 = (np.log1p(h.rolling(3).sum()) - np.log1p(h.rolling(3).sum()).rolling(720).mean().shift(1)) / np.log1p(h.rolling(3).sum()).rolling(720).std().shift(1)
ret4 = np.log(eth).diff(4)
rule = lambda s: np.where(s > 3, 1.0, 0.0)  # noqa: E731


def sep_events(zs, thr, gap="12h"):
    ev, last = [], None
    for t in zs.index[zs > thr]:
        if last is None or t - last >= pd.Timedelta(gap):
            ev.append(t); last = t
    return pd.DatetimeIndex(ev)


common = dict(close=eth, horizons=["4H", "8H", "12H"], primary="8H", expected_sign=1, controls={"ret4h_prev": ret4}, n_perm=3000, vol_window=168)
variants = [
    {"name": "z_log1p_usd_1h", "primary": True, "description": "z30d de log1p(USD liquidado en la hora); regla z>3 long, hold 8H",
     "result": battery.continuous(z.dropna(), rule=rule, hold="8H", **common)},
    {"name": "z_usd_3h", "description": "z30d de log1p(USD 3h)", "result": battery.continuous(z3.dropna(), **common)},
    {"name": "event_z3", "description": "event-study horas z>3 separadas >=12h, [0,8h]",
     "result": battery.event(eth, sep_events(z.dropna(), 3), "0h", "8h", expected_sign=1, n_placebo=3000)},
    {"name": "event_z4", "description": "event-study z>4, [0,8h]",
     "result": battery.event(eth, sep_events(z.dropna(), 4), "0h", "8h", expected_sign=1, n_placebo=3000)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T4", data_sources=[
    {"name": "Aave V3 mainnet Pool LiquidationCall (eth_getLogs vía RPC público mevblocker/tenderly)",
     "url": "https://etherscan.io/address/0x87870Bca3F3fD6335C3F4ce8392D69350B4fA4E2#events", "range": f"{liq.index[0]:%Y-%m-%d}..{liq.index[-1]:%Y-%m-%d} ({len(liq)} eventos)"},
    {"name": "Timestamps de bloque: BigQuery crypto_ethereum.blocks", "url": "https://console.cloud.google.com/marketplace/product/ethereum/crypto-ethereum-blockchain", "range": "2021-08.."},
    {"name": "Binance spot ETHUSDT 1h", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/ETHUSDT/1h/", "range": f"{eth.index[0]:%Y-%m-%d}..{eth.index[-1]:%Y-%m-%d}"}],
    notes=f"Solo Aave V3 Ethereum mainnet (no Compound v3 ni otras cadenas). Cobertura USD del campo debt: {cov:.1%} de los eventos valuados.")
print(doc["verdict"], doc["verdict_reasons"])
