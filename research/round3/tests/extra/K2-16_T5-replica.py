"""K2-16 — Fork/Upgrade Activation-Block Countdown ('buy the rumor, sell the news').

Ficha: docs/research/round3/k2-timing-metadata.md §K2-16.
Diseño fijado ANTES de mirar resultados:
- Eventos: activación de los 13 hardforks de Ethereum desde Byzantium (2017-10) hasta Fusaka (2025-12); el bloque/slot
  de activación se fija semanas antes (se verificaron los timestamps con eth_getBlockByNumber / fórmula de slot).
- Retorno de ETHUSDT spot 1h menos BTCUSDT (retorno anormal vs mercado). N=13: potencia baja (declarado).
- Primaria: pre-fork [-10d, 0h], signo +1 (buy the rumor). Placebo de ventanas de 10 d del propio ETH (régimen + hora).
- Variantes: [-5d,0h]; post-fork [1h,10d] con signo -1 (sell the news); panel ETH+BCH(forks semestrales
  de BCH con fecha nominal 15-may/15-nov 12:00 UTC) pre [-10d,0h].
- Forks anteriores a 2017-08 (DAO, Homestead...) no tienen spot en Binance: sin datos.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import pandas as pd  # noqa: E402

from harness import verdict  # noqa: E402
from t5 import panel, sources  # noqa: E402
from t5.calendars_forks import BCH_FORKS, ETH_FORKS  # noqa: E402

ID, TITLE = "K2-16", "Fork/Upgrade Activation Countdown (ETH + BCH)"
got, err = sources.prefetch_klines([("ETHUSDT", "1h", "spot", None, None), ("BTCUSDT", "1h", "spot", None, None),
                                    ("BCHUSDT", "1h", "spot", None, None)])
btc, eth, bch = got[("BTCUSDT", "spot")], got[("ETHUSDT", "spot")], got[("BCHUSDT", "spot")]
ev_eth = pd.DataFrame({"token": "ETH", "t": [t for _, t in ETH_FORKS]})
ev_eth = ev_eth[ev_eth["t"] > eth.index[0] + pd.Timedelta("12D")]
ev_bch = pd.DataFrame({"token": "BCH", "t": BCH_FORKS})
ev_bch = ev_bch[(ev_bch["t"] > bch.index[0] + pd.Timedelta("12D")) & (ev_bch["t"] < bch.index[-1] - pd.Timedelta("12D"))]
both = pd.concat([ev_eth, ev_bch], ignore_index=True)
px = {"ETH": eth, "BCH": bch}
kw = dict(benchmark=btc, n_placebo=5000, min_events=8)
variants = [
    {"name": "eth_pre10d", "primary": True, "description": "ETH [-10d,0h] +1",
     "result": panel.panel_event({"ETH": eth}, ev_eth, "-240h", "0h", expected_sign=1, **kw)},
    {"name": "eth_pre5d", "description": "ETH [-5d,0h] +1",
     "result": panel.panel_event({"ETH": eth}, ev_eth, "-120h", "0h", expected_sign=1, **kw)},
    {"name": "eth_post10d", "description": "ETH [1h,10d] signo -1 (sell the news)",
     "result": panel.panel_event({"ETH": eth}, ev_eth, "1h", "240h", expected_sign=-1, **kw)},
    {"name": "eth_bch_pre10d", "description": "ETH+BCH [-10d,0h] +1",
     "result": panel.panel_event(px, both, "-240h", "0h", expected_sign=1, **kw)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(
    ID, TITLE, variants=variants, tester="T5",
    data_sources=[
        {"name": "Historia de forks de Ethereum", "url": "https://ethereum.org/en/history/", "range": "2017-10..2025-12 (13 forks)"},
        {"name": "Bloques de activación verificados por RPC", "url": sources.TENDERLY, "range": "bloques 4.37M..15.54M"},
        {"name": "Upgrades BCH (calendario nominal)", "url": "https://upgradespecs.bitcoincashnode.org/", "range": "2018..2026"},
        {"name": "Binance spot 1h ETHUSDT/BCHUSDT/BTCUSDT", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/", "range": "2017-08..hoy"}],
    notes=("N=13 forks ETH (potencia baja: la ficha ya lo anticipa). No se corrigió por los forks cuyo bloque se definió <10 d antes "
           "(Muir Glacier, Arrow/Gray Glacier se fijaron con ~2-4 semanas; Merge/Shanghai con meses). Los forks de BCH (13 con datos) usan fecha nominal 15-may/15-nov 12:00 UTC. Con N=13 el test solo detecta efectos grandes (potencia baja); REFUTADA aquí significa 'sin evidencia', no 'efecto descartado'."))
print(doc["verdict"], doc["verdict_reasons"])
