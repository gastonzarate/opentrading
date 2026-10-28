"""Calendario de hardforks (activación). Fechas públicas (ethereum.org/en/history, ethereum/execution-specs,
Consensys/eth2 specs; BCH upgrade schedule en upgradespecs.bitcoincashnode.org). Verificación (RPC eth_getBlockByNumber): los
timestamps post-Merge se calculan como genesis_beacon(1606824023) + slot*12; los pre-Merge son el timestamp
del bloque de activación. BCH: fechas nominales de activación (MTP del 15-mayo/15-nov, ±horas)."""
import pandas as pd

GENESIS_BEACON = 1606824023


def _slot(epoch: int) -> pd.Timestamp:
    return pd.Timestamp(GENESIS_BEACON + epoch * 32 * 12, unit="s", tz="UTC")


ETH_FORKS = [  # (nombre, instante de activación UTC)
    ("Byzantium", pd.Timestamp("2017-10-16 05:22:11", tz="UTC")),            # bloque 4_370_000
    ("Constantinople/Petersburg", pd.Timestamp("2019-02-28 19:52:04", tz="UTC")),  # 7_280_000
    ("Istanbul", pd.Timestamp("2019-12-08 00:25:09", tz="UTC")),             # 9_069_000
    ("Muir Glacier", pd.Timestamp("2020-01-02 08:30:49", tz="UTC")),         # 9_200_000
    ("Berlin", pd.Timestamp("2021-04-15 10:07:03", tz="UTC")),               # 12_244_000
    ("London", pd.Timestamp("2021-08-05 12:33:42", tz="UTC")),               # 12_965_000
    ("Arrow Glacier", pd.Timestamp("2021-12-09 19:55:23", tz="UTC")),        # 13_773_000
    ("Gray Glacier", pd.Timestamp("2022-06-30 10:54:04", tz="UTC")),         # 15_050_000
    ("Paris (Merge)", pd.Timestamp("2022-09-15 06:42:42", tz="UTC")),        # 15_537_394
    ("Shanghai/Capella", _slot(194048)),
    ("Cancun/Deneb", _slot(269568)),
    ("Prague/Electra", _slot(364032)),
    ("Fusaka/Osaka", _slot(411392)),
]
BCH_FORKS = [pd.Timestamp(f"{y}-{md} 12:00:00", tz="UTC") for y in range(2018, 2027) for md in ("05-15", "11-15")
             if not (y == 2018 and md == "05-15") or True]
