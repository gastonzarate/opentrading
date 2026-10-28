"""K4-06 — Pre-Heartbeat Liquidation Clustering (Chainlink ETH/USD update clock x Aave V3 LiquidationCall).

Ficha: docs/research/round3/k4-defi-lag.md §K4-06 (señal sub-minuto => RESEARCH-ONLY; se testea igual).
Diseño fijado ANTES de mirar resultados:
- Datos: AnswerUpdated de los 3 aggregators Chainlink ETH/USD (fases 5-7: 0x37bc...a9e6, 0xe62b...50cc, 0x7d4e...fb5) desde el bloque 16 291 127
  y LiquidationCall de Aave V3 (K4-02). Ambos se conocen en su bloque.
- Test de mecanismo (primario, continuo, horario): señal = (edad del último update / 3600 s heartbeat) x |gap oráculo-spot| (Chainlink ETH/USD 1h de K4-05)
  conocida en la marca; "retorno" = intensidad de liquidación en las horas siguientes, modelada como el cambio de un índice acumulado
  exp(Σ log1p(USD liquidado en la hora / 1e3)) (así log(P(t+h)/P(t)) = Σ log1p de las próximas h horas). expected_sign=+1.
  Horizontes 1H,2H,4H; primario 1H. Controles: intensidad de la hora previa (persistencia) y |retorno| previo.
- Test de concentración (en notes, no entra al veredicto): fracción de USD liquidado dentro de los 5 bloques (~60 s) posteriores a un update con
  salto > 0.3 % vs null por desplazamiento circular aleatorio (1-30 d) de las liquidaciones, 2000 réplicas.
- Variantes (3): edad x |gap| [primaria]; solo |gap|; solo edad.
- research_only=True (la parte accionable es sub-minuto); el veredicto estadístico se conserva en verdict_auto.
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from harness import battery, verdict  # noqa: E402
from harness.data import binance, chain  # noqa: E402

ID, TITLE = "K4-06", "Pre-Heartbeat Liquidation Clustering"
AGG = ["0x37bc7498f4ff12c19678ee8fe19d713b87f6a9e6", "0xe62b71cf983019bff55bc83b48601ce8419650cc", "0x7d4e742018fb52e48b08be73d041c18b21de6fb5"]
TA = chain.topic("AnswerUpdated(int256,uint256,uint256)")
au = chain.get_logs(AGG, TA, 16_291_127, None, "cl_ethusd_answerupdated")
au["price"] = au["t1"].map(lambda t: chain.signed(int(t, 16))) / 1e8
au["ts"] = chain.block_ts(au["block"]).array
au = au.dropna(subset=["ts"]).drop_duplicates("block", keep="last").sort_values("block")
au["jump"] = au["price"].pct_change().abs()
eth = binance.klines("ETHUSDT", "1h", "spot")["close"]
prices = {"ETHUSDT": eth, "BTCUSDT": binance.klines("BTCUSDT", "1h", "spot")["close"], "LINKUSDT": binance.klines("LINKUSDT", "1h", "spot")["close"]}
liq = chain.aave_liquidations()
liq["usd"] = chain.usd_value(liq, "debt_to_cover", "debt", prices).fillna(0.0)
# ---- concentración
big = au[au["jump"] > 0.003]
blocks_big = big["block"].to_numpy()
lb = liq["block"].to_numpy(); lu = liq["usd"].to_numpy()


def share_after(lbk, lusd, ub, n=5):
    pos = np.searchsorted(ub, lbk, side="right") - 1
    ok = pos >= 0
    d = np.full(len(lbk), 10**9); d[ok] = lbk[ok] - ub[pos[ok]]
    return lusd[(d >= 0) & (d <= n)].sum() / max(lusd.sum(), 1.0)


obs = share_after(lb, lu, blocks_big)
rng = np.random.default_rng(0)
nulls = []
for _ in range(2000):
    sh = rng.integers(7200, 7200 * 30)  # bloques ~1-30 días
    span = lb.max() - lb.min() + 1
    nulls.append(share_after(lb.min() + (lb - lb.min() + sh) % span, lu, blocks_big))
nulls = np.array(nulls)
p_conc = float((np.sum(nulls >= obs) + 1) / (len(nulls) + 1))
cover = len(blocks_big) * 6 / (lb.max() - lb.min())
# ---- continuo horario
cl = chain.chainlink_series("ETH/USD", "1h")
hours = cl.index
gap = ((cl["price"] - eth.reindex(hours)) / eth.reindex(hours)).abs()
age_frac = cl["age_s"] / 3600.0
h = liq["usd"].resample("1h", label="right", closed="right").sum().reindex(pd.date_range(hours[0], hours[-1], freq="1h"), fill_value=0.0)
inten = np.log1p(h / 1e3)
idx = np.exp(inten.cumsum()).rename("liq_index")
prev_int = inten
absret = np.log(eth).diff().abs()
common = dict(close=idx, horizons=["1H", "2H", "4H"], primary="1H", expected_sign=1, controls={"prev_liq_intensity": prev_int, "abs_ret_prev": absret}, n_perm=3000, vol_window=168)
variants = [
    {"name": "age_x_gap", "primary": True, "description": "(edad/3600) x |gap oráculo-spot| vs intensidad de liquidación próxima hora",
     "result": battery.continuous((age_frac * gap).dropna(), **common)},
    {"name": "gap_only", "description": "|gap|", "result": battery.continuous(gap.dropna(), **common)},
    {"name": "age_only", "description": "edad/3600", "result": battery.continuous(age_frac.dropna(), **common)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
print("concentración: obs", obs, "null medio", nulls.mean(), "p", p_conc)
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T4", research_only=True, data_sources=[
    {"name": "Chainlink ETH/USD aggregators AnswerUpdated (eth_getLogs RPC público)", "url": "https://data.chain.link/feeds/ethereum/mainnet/eth-usd",
     "range": f"{au['ts'].iloc[0]:%Y-%m-%d}..{au['ts'].iloc[-1]:%Y-%m-%d} ({len(au)} updates; {len(big)} con salto>0.3 %)"},
    {"name": "Aave V3 LiquidationCall (eth_getLogs RPC público)", "url": "https://etherscan.io/address/0x87870Bca3F3fD6335C3F4ce8392D69350B4fA4E2#events", "range": f"{liq.index[0]:%Y-%m-%d}..{liq.index[-1]:%Y-%m-%d} ({len(liq)})"},
    {"name": "Binance spot ETHUSDT 1h", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/ETHUSDT/1h/", "range": f"{eth.index[0]:%Y-%m-%d}..{eth.index[-1]:%Y-%m-%d}"}],
    notes=(f"Concentración mecánica: las liquidaciones solo se habilitan con el update del oráculo; descriptivo, no señal. RESEARCH-ONLY (acción sub-minuto). Concentración: {obs:.1%} del USD liquidado cae dentro de 5 bloques tras un update con salto>0.3 % "
           f"(esos bloques cubren {cover:.2%} del tiempo); null circular medio {nulls.mean():.1%}, p={p_conc:.4f}. Aave V3 mainnet únicamente."))
print(doc["verdict"], doc["verdict_auto"], doc["verdict_reasons"])
