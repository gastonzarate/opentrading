"""Features de opciones Deribit para los tests de T2 (trades históricos + snapshots Tardis)."""
import re

import numpy as np
import pandas as pd

MONTHS = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
_RX = re.compile(r"^(?P<cur>[A-Z]+)-(?P<d>\d{1,2})(?P<m>[A-Z]{3})(?P<y>\d{2})-(?P<k>[\d.d]+)-(?P<t>[CP])$")


def parse_instrument(name: str):
    m = _RX.match(name)
    if not m:
        return None
    exp = pd.Timestamp(year=2000 + int(m["y"]), month=MONTHS[m["m"]], day=int(m["d"]), hour=8, tz="UTC")
    return exp, float(m["k"].replace("d", ".")), m["t"]


def load_trades(cur: str, start, end) -> pd.DataFrame:
    """Trades de opciones con columnas parseadas: expiry, strike, cp, dte (días a expiración), mny=ln(K/F), notional USD."""
    from harness.data import deribit_trades as dt

    frames = []
    for d in pd.date_range(start, end, freq="D"):
        try:
            f = dt.day(cur, d)
        except Exception:  # noqa: BLE001
            continue
        if len(f):
            frames.append(f)
    df = pd.concat(frames)
    meta = {n: parse_instrument(n) for n in df["instrument_name"].unique()}
    meta = {k: v for k, v in meta.items() if v}
    ex = df["instrument_name"].map(lambda n: meta[n][0] if n in meta else pd.NaT)
    df = df[ex.notna()].copy()
    ex = ex[ex.notna()]
    df["expiry"] = pd.DatetimeIndex(ex.dt.tz_convert("UTC").dt.tz_localize(None)).tz_localize("UTC")
    df["strike"] = df["instrument_name"].map(lambda n: meta[n][1])
    df["cp"] = df["instrument_name"].map(lambda n: meta[n][2])
    df["dte"] = (df["expiry"].to_numpy() - df.index.to_numpy()).astype("timedelta64[s]").astype(float) / 86400
    df["mny"] = np.log(df["strike"] / df["index_price"])
    df["usd"] = df["amount"] * df["index_price"]
    return df


def max_pain(oi: pd.DataFrame) -> float:
    """oi: columnas strike, cp ('C'/'P'), oi. Strike que minimiza el pago total a los tenedores."""
    ks = np.sort(oi["strike"].unique())
    c = oi[oi.cp == "C"].groupby("strike")["oi"].sum().reindex(ks, fill_value=0.0).to_numpy()
    p = oi[oi.cp == "P"].groupby("strike")["oi"].sum().reindex(ks, fill_value=0.0).to_numpy()
    pay = [(c * np.maximum(s - ks, 0)).sum() + (p * np.maximum(ks - s, 0)).sum() for s in ks]
    return float(ks[int(np.argmin(pay))])
