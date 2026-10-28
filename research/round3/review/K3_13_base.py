"""Reutiliza K3-13_rerun.py (nombre con guion) para los scripts de conciliación."""
import importlib.util
import pathlib

import pandas as pd

_spec = importlib.util.spec_from_file_location("k313", pathlib.Path(__file__).with_name("K3-13_rerun.py"))
k313 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(k313)
table, at_830, vintages, close = k313.table, k313.at_830, k313.vintages, k313.close


def one_per_month(d, prefer_friday):
    g = pd.DataFrame({"d": d})
    g["m"] = g["d"].dt.to_period("M")
    if prefer_friday:
        g["k"] = g["d"].dt.dayofweek != 4
        g = g.sort_values(["m", "k", "d"]).groupby("m").head(1)
    else:
        g = g.sort_values(["m", "d"]).groupby("m").tail(1)
    return pd.DatetimeIndex(g["d"].sort_values())


def build():
    nfp = one_per_month(vintages("UNRATE"), True)
    cpi = one_per_month(vintages("CPILFESL"), False)
    rel = at_830(nfp).union(at_830(cpi))
    ev = table(rel)
    wd = pd.bdate_range("2017-09-25", close.index[-1].tz_convert(None).normalize() - pd.Timedelta("1D"))
    rel_days = pd.DatetimeIndex([d.tz_convert("America/New_York").tz_localize(None).normalize() for d in rel])
    gen = table(at_830(wd[~wd.isin(rel_days)]))
    return ev, gen
