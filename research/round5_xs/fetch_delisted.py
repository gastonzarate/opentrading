"""T-12 · baja de data.binance.vision barras 1d y funding mensual de TODOS los perps USDT-M (listados y deslistados).

Uso: ~/.cache/opentrading_round4/venv/bin/python research/round5_xs/fetch_delisted.py
Salida: ~/.cache/opentrading_round5/allperps_daily.pkl  {"close","qvol","funding","first","last","fetched_at","symbols"}
Solo meses completos publicados (hasta 2026-10). No usa keys.
"""
import io
import os
import pickle
import re
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import requests

S3 = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
DL = "https://data.binance.vision/"
OUTD = os.path.expanduser("~/.cache/opentrading_round5")
OUT = os.path.join(OUTD, "allperps_daily.pkl")
SES = requests.Session()


def list_prefix(prefix, delim=True):
    keys, prefs, marker = [], [], ""
    while True:
        p = {"prefix": prefix, "marker": marker}
        if delim:
            p["delimiter"] = "/"
        for _ in range(6):
            try:
                t = SES.get(S3, params=p, timeout=60).text
                break
            except Exception:  # noqa: BLE001
                time.sleep(1)
        else:
            raise RuntimeError(prefix)
        keys += re.findall(r"<Key>([^<]+)</Key>", t)
        prefs += re.findall(r"<Prefix>([^<]+)</Prefix>", t)[1:]
        if "<IsTruncated>true</IsTruncated>" not in t:
            return keys, prefs
        nm = re.findall(r"<NextMarker>([^<]+)</NextMarker>", t)
        marker = nm[0] if nm else (keys[-1] if keys else prefs[-1])


def get_csv(key, cols):
    for _ in range(4):
        try:
            r = SES.get(DL + key, timeout=60)
            if r.status_code == 404:
                return None
            r.raise_for_status()
            z = zipfile.ZipFile(io.BytesIO(r.content))
            raw = z.read(z.namelist()[0]).decode()
            first = raw.split("\n", 1)[0]
            hdr = 0 if not first[:1].isdigit() else None
            return pd.read_csv(io.StringIO(raw), header=hdr, names=None if hdr == 0 else cols)
        except Exception:  # noqa: BLE001
            continue
    raise RuntimeError(key)


KCOLS = ["open_time", "open", "high", "low", "close", "volume", "close_time", "quote_volume", "count",
         "taker_buy_volume", "taker_buy_quote_volume", "ignore"]
FCOLS = ["calc_time", "funding_interval_hours", "last_funding_rate"]


def one(sym):
    cp = os.path.join(OUTD, "sym", sym + ".pkl")
    if os.path.exists(cp):
        return sym, pickle.load(open(cp, "rb"))
    v = _one(sym)
    os.makedirs(os.path.dirname(cp), exist_ok=True)
    pickle.dump(v[1], open(cp, "wb"))
    return v


def _one(sym):
    kk, _ = list_prefix(f"data/futures/um/monthly/klines/{sym}/1d/", delim=False)
    fk, _ = list_prefix(f"data/futures/um/monthly/fundingRate/{sym}/", delim=False)
    kk = [k for k in kk if k.endswith(".zip")]
    fk = [k for k in fk if k.endswith(".zip")]
    ks = [get_csv(k, KCOLS) for k in kk]
    ks = [k for k in ks if k is not None and len(k)]
    if not ks:
        return sym, None
    k = pd.concat(ks)
    k.columns = [c.strip() for c in k.columns]
    k["t"] = pd.to_datetime(k["open_time"].astype("int64"), unit="ms")
    k = k.drop_duplicates("t").set_index("t").sort_index()
    fs = [get_csv(x, FCOLS) for x in fk]
    fs = [x for x in fs if x is not None and len(x)]
    f = None
    if fs:
        f = pd.concat(fs)
        f.columns = [c.strip() for c in f.columns]
        f["t"] = pd.to_datetime(f["calc_time"].astype("int64"), unit="ms").dt.round("1min")
        f = f.drop_duplicates("t").set_index("t").sort_index()["last_funding_rate"].astype(float)
    return sym, (k["close"].astype(float), k["quote_volume"].astype(float), f)


def main():
    os.makedirs(OUTD, exist_ok=True)
    _, prefs = list_prefix("data/futures/um/monthly/klines/")
    syms = sorted({p.rstrip("/").split("/")[-1] for p in prefs})
    syms = [s for s in syms if s.endswith("USDT") and "_" not in s]
    print("symbols", len(syms), flush=True)
    close, qv, fund = {}, {}, {}
    with ThreadPoolExecutor(96) as ex:
        for i, (s, v) in enumerate(ex.map(one, syms)):
            if v is None:
                continue
            close[s], qv[s], f = v
            if f is not None:
                fund[s] = f
            if i % 50 == 0:
                print(i, s, flush=True)
    C = pd.DataFrame(close).sort_index()
    Q = pd.DataFrame(qv).sort_index()
    first = {s: C[s].first_valid_index() for s in C}
    last = {s: C[s].last_valid_index() for s in C}
    pickle.dump({"close": C, "qvol": Q, "funding": fund, "first": first, "last": last, "symbols": list(C.columns),
                 "fetched_at": pd.Timestamp.now("UTC").isoformat(), "source": "data.binance.vision monthly 1d + fundingRate"},
                open(OUT, "wb"))
    open(os.path.join(OUTD, "FETCH_DONE"), "w").write(f"ok {len(C.columns)}\n")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001
        os.makedirs(OUTD, exist_ok=True)
        open(os.path.join(OUTD, "FETCH_DONE"), "w").write(f"FAIL {e!r}\n")
        raise
