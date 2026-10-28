"""K4-22 — CDP Stability-Fee Shock -> Collateral Pressure (Maker/Sky ETH-A).

Ficha: docs/research/round3/k4-defi-lag.md §K4-22.
Diseño fijado ANTES de mirar resultados:
- Datos: Jug.ilks('ETH-A').duty (0x19c0...f1F1) vía eth_call histórico cada 6 h desde 2022-06; APR = duty^(31 536 000) - 1.
  Cambio detectado en la primera marca de 6 h posterior a la ejecución (available_at conservador).
- Primaria (continua, on_update): signal = ΔAPR de la stability fee ETH-A (pp) vs ETHUSDT spot 1d, expected_sign=-1
  (sube fee -> cierres de vaults -> presión bajista). Horizontes 2D,3D,5D; primario 3D.
- Variantes (3): ΔAPR continuo [primaria]; event-study subidas de fee [0,5d] expected -1; event-study bajadas [0,5d] expected +1.
- SUB-POWERED: ~32 cambios. Solo ETH-A (ETH-B/C no testeados).
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import pandas as pd  # noqa: E402
from harness import battery, verdict  # noqa: E402
from harness.data import binance, chain  # noqa: E402

ID, TITLE = "K4-22", "CDP Stability-Fee Shock -> Collateral Pressure"
JUG = "0x19c0976f590D67707E62397C87829d896Dc0f1F1"
ilk = "ETH-A".encode().hex().ljust(64, "0")
j = chain.call_series("maker_jug_ethA", JUG, chain.topic("ilks(bytes32)")[:10] + ilk, "6h", "2022-06-01")
apr = j["raw"].map(lambda r: (chain.word(r, 0) / 1e27) ** 31536000 - 1).round(5)
dd = apr.diff().dropna()
chg = dd[dd.abs() > 1e-5]
up, dn = pd.DatetimeIndex(chg[chg > 0].index), pd.DatetimeIndex(chg[chg < 0].index)
px1d = binance.klines("ETHUSDT", "1d", "spot")["close"]
px1h = binance.klines("ETHUSDT", "1h", "spot")["close"]
variants = [
    {"name": "dfee_cont", "primary": True, "description": "ΔAPR stability fee ETH-A (on_update) vs ETH 2D/3D/5D, expected -1",
     "result": battery.continuous(chg * 100, close=px1d, horizons=["2D", "3D", "5D"], primary="3D", expected_sign=-1, decision="on_update", n_perm=5000)},
    {"name": "ev_up", "description": f"event-study subidas de fee (n={len(up)}) [0,5d], expected -1",
     "result": battery.event(px1h, up, "0h", "120h", expected_sign=-1, n_placebo=3000)},
    {"name": "ev_down", "description": f"event-study bajadas de fee (n={len(dn)}) [0,5d], expected +1",
     "result": battery.event(px1h, dn, "0h", "120h", expected_sign=1, n_placebo=3000)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T4", data_sources=[
    {"name": "MakerDAO/Sky Jug.ilks(ETH-A) (eth_call histórico, RPC público mevblocker)", "url": "https://etherscan.io/address/0x19c0976f590D67707E62397C87829d896Dc0f1F1",
     "range": f"{chg.index[0]:%Y-%m-%d}..{chg.index[-1]:%Y-%m-%d} ({len(chg)} cambios: {len(up)} subidas, {len(dn)} bajadas)"},
    {"name": "Binance spot ETHUSDT 1h / 1d", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/ETHUSDT/", "range": f"{px1h.index[0]:%Y-%m-%d}..{px1h.index[-1]:%Y-%m-%d}"}],
    notes="REFUTADA por falta de potencia (n=32 cambios; null p=0.72). SUB-POWERED. Las subidas de fee coinciden en fecha con cambios de DSR (mismos spells): confunde con K4-21.")
print(doc["verdict"], doc["verdict_reasons"])
