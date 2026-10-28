import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import warnings  # noqa: E402
warnings.filterwarnings("ignore")
import pandas as pd  # noqa: E402
from harness.data import aave_gov_events, binance  # noqa: E402


def load_prices(symbols):
    px = {}
    for s in sorted(set(symbols)):
        try:
            px[s] = binance.klines(s, "1h", "spot")["close"]
        except Exception as e:  # noqa: BLE001
            print("sin precios", s, str(e)[:60])
    return px


def events_from(mask_col, d, default=None):
    out = []
    for r in d[d[mask_col]].itertuples():
        sym = r.sym if isinstance(r.sym, str) and r.sym else default
        if sym:
            out.append((pd.Timestamp(r.executed_ts), sym))
    return out
