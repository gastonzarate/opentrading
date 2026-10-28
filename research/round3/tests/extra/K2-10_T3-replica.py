"""K2-10 — Stablecoin Mint/Redeem Authorization Timing (cadencia de mints de USDC/USDT en Ethereum).

Ficha: docs/research/round3/k2-timing-metadata.md §K2-10.
Datos: eth_getLogs (RPC público, sin BigQuery; token_transfers costaría 473 GB): USDC Transfer desde la dirección cero (mints) y hacia ella (burns),
USDT evento Issue (233 emisiones). Timestamp = ancla POSTERIOR más cercana (cada 100 bloques, ~20 min; BigQuery crypto_ethereum.blocks, 0.3 GB): nunca adelanta el evento respecto de su
bloque real (available_at conservador, error de hasta ~20 min hacia adelante; la señal es diaria y se publica al cierre del día).
Nota: los mints de USDC incluyen mints de CCTP (puentes entre cadenas), que no son capital nuevo: se prueba también el neto (mint - burn).
Diseño fijado ANTES de mirar resultados:
- Día UTC d, volumen mint USD M_d (USDC + USDT). Aceleración a_d = ln( suma_7d(M) / (suma_28d(M)/4) ); z causal 90 d; publicada al cierre del día (índice d+1d).
- Hipótesis: mints acelerando => capital entrando => retorno fwd de BTC POSITIVO (expected_sign=+1). Primaria: horizontes 1D/3D/7D (primaria 3D),
  IC parcial controlando rv y el cambio de supply neto 7d (mint-burn, el 'nivel' ya refutado). Regla: long si z>1, hold 3D.
- Variantes: solo conteo de mints USDC; neto (mint-burn) 7d vs 28d.
"""
<<<<<<<< HEAD:research/round3/tests/K2-10.py
import pathlib
========
# RÉPLICA no oficial (T3 / apoyo a T5): el veredicto oficial de esta hipótesis es de otro tester (ver results/extra/*_T3-replica.json).
# Re-correr este script escribiría results/<ID>.json (oficial); no hacerlo sin cambiar el destino.
>>>>>>>> d23ec35:research/round3/tests/extra/K2-10_T3-replica.py
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from harness import battery, verdict  # noqa: E402
from harness.data import bigquery, binance, chain  # noqa: E402

ID, TITLE = "K2-10", "Stablecoin Mint/Redeem Authorization Timing"
T = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
Z = "0x" + "00" * 32
USDC, USDT = "0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48", "0xdac17f958d2ee523a2206206994597c13d831ec7"
ISSUE = "0xcb8241adb0c3fdb35b70c24ce35c5eb0c17af7431c99f827d44a445ca624176a"

anch = bigquery.query("SELECT number, timestamp AS ts FROM `bigquery-public-data.crypto_ethereum.blocks` WHERE MOD(number,100)=0 AND number>=6000000 ORDER BY number",
                      tester="T2", hid="K2-10", max_gb=5, note="block anchors cada 100 bloques")
bn = anch["number"].to_numpy(dtype="int64")
bt = np.array([t.timestamp() for t in pd.to_datetime(anch["ts"], utc=True)])


def to_day(df):
    k = np.minimum(np.searchsorted(bn, df["block"].to_numpy(dtype="int64"), side="left"), len(bn) - 1)
    ts = bt[k]  # ancla igual o posterior al bloque: no adelanta el evento
    return pd.to_datetime(ts, unit="s", utc=True).floor("D").as_unit("ns")


def daily(name, addr, t0, extra, start, usd=True):
    df = chain.get_logs(addr, t0, start, None, key=name, topics_extra=extra)
    df = df[df["block"] >= bn[0]].copy()
    df["day"] = to_day(df)
    df["amt"] = df["data"].map(lambda d: int(d[2:66], 16)) / 1e6
    g = df.groupby("day")["amt"].agg(["sum", "count"])
    return g


um, ub, ui = (daily("usdc_mint", USDC, T, (Z,), 6_082_465), daily("usdc_burn", USDC, T, (None, Z), 6_082_465),
              daily("usdt_issue", USDT, ISSUE, (), 4_634_748))
idx = pd.date_range(pd.Timestamp("2018-09-01", tz="UTC"), pd.Timestamp.now(tz="UTC").floor("D") - pd.Timedelta("1D"), freq="D", tz="UTC").as_unit("ns")
M = (um["sum"].reindex(idx, fill_value=0) + ui["sum"].reindex(idx, fill_value=0))
Mc = um["count"].reindex(idx, fill_value=0).astype(float)
B = ub["sum"].reindex(idx, fill_value=0)
net = M - B


def accel(x):
    a = np.log((x.rolling(7).sum() + 1) / ((x.rolling(28).sum() + 4) / 4))
    z = (a - a.rolling(90).mean()) / a.rolling(90).std()
    z.index = z.index + pd.Timedelta("1D")  # publicada al cierre del día
    return z.dropna()


z_main, z_cnt = accel(M), accel(Mc)
netchg = (net.rolling(7).sum() / 1e9)
netchg.index = netchg.index + pd.Timedelta("1D")
z_net = accel(net.clip(lower=0))
px = binance.klines("BTCUSDT", "1h", "spot", start="2019-01-01")["close"]
common = dict(horizons=["1D", "3D", "7D"], primary="3D", expected_sign=1, max_age="2D", n_perm=2000, vol_window=168)
rule = lambda s: np.where(s > 1, 1, 0)  # noqa: E731
variants = [
    {"name": "mint_usd_accel", "primary": True, "description": "aceleración 7d/28d del volumen mint (USDC+USDT), control supply neto 7d",
     "result": battery.continuous(z_main, px, controls={"net_supply_7d": netchg.dropna()}, rule=rule, hold="3D", **common)},
    {"name": "mint_count_accel", "description": "aceleración del conteo de mints USDC",
     "result": battery.continuous(z_cnt, px, controls={"net_supply_7d": netchg.dropna()}, rule=rule, hold="3D", **common)},
    {"name": "net_accel", "description": "aceleración de (mint-burn)+",
     "result": battery.continuous(z_net, px, rule=rule, hold="3D", **common)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(
    ID, TITLE, variants=variants, tester="T2 (apoyo a T5)",
    data_sources=[
        {"name": "Ethereum eth_getLogs USDC Transfer desde/hacia 0x0 (RPC público)", "url": "https://rpc.mevblocker.io",
         "range": f"mints {len(um)} días, {int(um['count'].sum())} eventos; burns {int(ub['count'].sum())}"},
        {"name": "USDT evento Issue(uint256)", "url": "https://etherscan.io/address/0xdac17f958d2ee523a2206206994597c13d831ec7",
         "range": f"{int(ui['count'].sum())} eventos"},
        {"name": "BigQuery crypto_ethereum.blocks (anclas de tiempo)", "url": "https://console.cloud.google.com/bigquery?p=bigquery-public-data&d=crypto_ethereum", "range": "0.3 GB"},
        {"name": "Binance spot BTCUSDT 1h", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/BTCUSDT/1h/", "range": f"{px.index[0]:%Y-%m-%d}.."}],
    notes=("Los mints de USDC incluyen CCTP (cross-chain): ruido sobre la señal de 'capital nuevo'. Timestamps = ancla posterior (cada 100 bloques, ~20 min), nunca anteriores al bloque real. "
           "USDT: Issue(uint256) verificado por conteo (233 eventos) sin descifrar tesorería vs. emisión a mercado. Marginal sobre supply: ver IC parcial con control net_supply_7d."))
print(doc["verdict"], doc["verdict_reasons"])
