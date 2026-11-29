"""Slashings de la beacon chain de Ethereum desde un nodo público (sin key): publicnode.

`slashings()` -> DataFrame [validator, slashed_at (UTC), cred (withdrawal_credentials)] con TODOS los validadores slasheados
(el estado `head` conserva a todos los validadores históricos). Epoch del slashing = withdrawable_epoch − 8192
(EPOCHS_PER_SLASHINGS_VECTOR; en el slashing withdrawable_epoch = max(previo, epoch + 8192), así que es exacto salvo que el
validador ya tuviera un withdrawable posterior, caso raro que solo atrasa el evento). Tiempo = génesis 1606824023 + epoch×384 s.
Las credenciales 0x01 permiten agrupar por operador (dirección de retiro).
"""
from __future__ import annotations

import pandas as pd

from ..cache import cached_frame
from ..http import get_json

URL = "https://ethereum-beacon-api.publicnode.com/eth/v1/beacon/states/head/validators"
GENESIS = 1606824023
STATUS = "active_slashed,exited_slashed,withdrawal_possible,withdrawal_done"


def slashings() -> pd.DataFrame:
    def fetch():
        j = get_json(URL, {"status": STATUS})["data"]
        rows = []
        for v in j:
            x = v["validator"]
            if x["slashed"]:
                ep = int(x["withdrawable_epoch"]) - 8192
                rows.append({"validator": int(v["index"]), "slashed_at": pd.to_datetime(GENESIS + ep * 384, unit="s", utc=True), "cred": x["withdrawal_credentials"]})
        df = pd.DataFrame(rows).sort_values("slashed_at").reset_index(drop=True)
        df["slashed_at"] = df["slashed_at"].dt.as_unit("ns")
        return df

    return cached_frame("beacon", "slashings_head", fetch, ttl=24 * 3600.0, meta={"url": URL, "status": STATUS})


def clusters(df: pd.DataFrame, min_n: int = 10, gap: str = "24h") -> pd.DataFrame:
    """Racimos de slashings de una misma credencial de retiro (mismo operador) separados <gap. available_at = hora del
    slashing número `min_n` del racimo (cuando el racimo ya es observable)."""
    out = []
    for cred, g in df.groupby("cred"):
        t = g["slashed_at"].sort_values().reset_index(drop=True)
        start = 0
        for i in range(1, len(t) + 1):
            if i == len(t) or t[i] - t[i - 1] > pd.Timedelta(gap):
                n = i - start
                if n >= min_n:
                    out.append({"cred": cred, "n": n, "first": t[start], "avail": t[start + min_n - 1]})
                start = i
    return pd.DataFrame(out).sort_values("avail").reset_index(drop=True) if out else pd.DataFrame(columns=["cred", "n", "first", "avail"])
