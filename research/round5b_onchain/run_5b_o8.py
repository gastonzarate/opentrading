"""Ronda 5B (T-41): O8 market makers y fondos depositando tokens a exchanges (PREREG_5B.md §O8).

Dato: bigquery-public-data.crypto_ethereum.token_transfers desde 2022-01-01, origen = wallet con nameTag de
dawsbot/eth-labels de un MM/fondo conocido (MM_RE de bq_o8.py, 71 wallets), destino = wallet de exchange (CEX_RE).
Valor en USD = cantidad × close 1h del perp USDT-M de Binance del token (símbolo o 1000símbolo); WETH→ETH,
WBTC→BTC; stablecoins fuera. Regla: transferencia ≥ US$1 M → short del perp en h+1h15m, salida 95 velas,
1/5 del capital por evento, máximo 5 abiertas (global).

    cd research/round4_hf && ~/.cache/opentrading_round4/venv/bin/python ../round5b_onchain/run_5b_o8.py

Salida: out/results_5b_o8.json, daily_5b_O8.csv y DONE_5b_o8. Cachea velas en data/o8_perps.pkl.
"""
import json
import os
import pickle
import sys
import time
import traceback

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_5b_cm as C  # noqa: E402

L, R4B, R9 = C.L, C.R4B, C.R9
N_TOTAL = 540          # 539 tras O6 + O8
START = pd.Timestamp("2022-01-01")
STABLE = {"USDT", "USDC", "DAI", "BUSD", "TUSD", "FDUSD", "USDP", "PYUSD", "USDE", "FRAX", "LUSD", "GUSD", "USDD",
          "SUSD", "EURT", "EURC", "PAXG", "XAUT", "USD0", "USDS", "CRVUSD", "GHO", "RLUSD"}
ALIAS = {"WETH": "ETH", "WBTC": "BTC", "STETH": "ETH", "WSTETH": "ETH", "CBETH": "ETH", "RETH": "ETH"}
PERPS = os.path.join(C.DATA, "o8_perps.pkl")


def fetch(sym, interval):
    step = {"15m": 15, "1h": 60}[interval] * 60 * 1000
    rows, s = [], int(START.tz_localize("UTC").timestamp() * 1000)
    while True:
        b = L._get(L.FAPI, "/fapi/v1/klines", {"symbol": sym, "interval": interval, "startTime": s, "limit": 1500})
        if not b:
            break
        rows += b
        s = b[-1][0] + step
        if len(b) < 1500:
            break
        time.sleep(0.12)
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows).iloc[:, [0, 1, 2, 3, 4, 5, 9]]
    df.columns = ["t", "open", "high", "low", "close", "volume", "taker_buy"]
    df["t"] = pd.to_datetime(df["t"], unit="ms")
    df = df.set_index("t").astype(float)
    df = df[~df.index.duplicated()]
    now = pd.Timestamp.now("UTC").tz_localize(None).floor("15min")
    return df[df.index < now]


def fetch_funding(sym):
    rows, s = [], int(START.tz_localize("UTC").timestamp() * 1000)
    while True:
        b = L._get(L.FAPI, "/fapi/v1/fundingRate", {"symbol": sym, "startTime": s, "limit": 1000})
        if not b:
            break
        rows += b
        s = b[-1]["fundingTime"] + 1
        if len(b) < 1000:
            break
        time.sleep(0.2)
    if not rows:
        return pd.Series(dtype=float)
    df = pd.DataFrame(rows)
    df["t"] = pd.to_datetime(df["fundingTime"], unit="ms").dt.floor("min")
    return df.set_index("t")["fundingRate"].astype(float)


def perp_map():
    info = L._get(L.FAPI, "/fapi/v1/exchangeInfo", {})
    syms = {s["symbol"] for s in info["symbols"] if s.get("contractType") == "PERPETUAL" and s["quoteAsset"] == "USDT"}
    return syms


def transfers():
    df = pd.read_csv(os.path.join(C.DATA, "mm_to_cex_2022.csv.gz"))
    df = df[df["sym"].notna() & df["dec"].notna()].copy()
    df["sym"] = df["sym"].astype(str).str.upper().str.strip()
    df["base"] = df["sym"].map(lambda s: ALIAS.get(s, s))
    df = df[~df["base"].isin(STABLE)]
    df["amt"] = pd.to_numeric(df["raw"], errors="coerce") / np.power(10.0, df["dec"].astype(float))
    df["ts"] = pd.to_datetime(df["ts"], utc=True).dt.tz_convert(None)
    return df[df["amt"] > 0]


def load_perps(tr):
    cache = pickle.load(open(PERPS, "rb")) if os.path.exists(PERPS) else {"h1": {}, "k15": {}, "f": {}, "sym": {}}
    live = perp_map()
    for b in sorted(tr["base"].unique()):
        if b in cache["sym"]:
            continue
        p = next((c for c in (b + "USDT", "1000" + b + "USDT") if c in live), None)
        cache["sym"][b] = p
        if p:
            print("1h", p, flush=True)
            cache["h1"][p] = fetch(p, "1h")
    pickle.dump(cache, open(PERPS, "wb"))
    return cache


def usd_events(tr, cache):
    out = []
    for b, g in tr.groupby("base"):
        p = cache["sym"].get(b)
        if not p or p not in cache["h1"] or cache["h1"][p].empty:
            continue
        mult = 1000.0 if p.startswith("1000") else 1.0
        h = g["ts"].dt.floor("h")
        px = cache["h1"][p]["close"].reindex(h).to_numpy() / mult   # cierre de la hora de la transferencia
        gg = g.assign(hour=h.to_numpy(), usd=g["amt"].to_numpy() * px, pair=p)
        out.append(gg[gg["usd"].notna()])
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


_S = {}


def o8(raw, thr=1e6, hold=95):
    ev = _S["ev"]
    ev = ev[ev["usd"] >= thr]
    trades = []
    for p, g in ev.groupby("pair"):
        k15 = _S["cache"]["k15"][p]
        dec = (g["hour"].drop_duplicates() + pd.Timedelta("1h"))   # señal al cierre de la vela que abre h+1h → entrada h+1h15m
        sig = pd.Series(0, index=k15.index)
        sig.loc[pd.DatetimeIndex(dec).intersection(k15.index)] = -1
        t = L.trades_from_signals(k15, sig.to_numpy(), hold, _S["cache"]["f"][p])
        t["pair"] = p
        trades.append(t)
    t = pd.concat(trades, ignore_index=True).sort_values("t_in").reset_index(drop=True)
    t = t[t["t_in"] >= START]
    keep, open_out = [], []
    for i, r in t.iterrows():                     # máximo 5 abiertas en total
        open_out = [x for x in open_out if x > r["t_in"]]
        if len(open_out) < 5:
            keep.append(i)
            open_out.append(r["t_out"])
    return t.loc[keep].reset_index(drop=True)


ROB = (("thr=0.8M", {"thr": 8e5}), ("thr=1.2M", {"thr": 1.2e6}), ("hold=76", {"hold": 76}), ("hold=114", {"hold": 114}))


def main():
    os.makedirs(C.OUT, exist_ok=True)
    tr = transfers()
    cache = load_perps(tr)
    ev = usd_events(tr, cache)
    need = sorted(ev.loc[ev["usd"] >= 8e5, "pair"].unique())
    for p in need:
        if p not in cache["k15"]:
            print("15m", p, flush=True)
            cache["k15"][p] = fetch(p, "15m")
            cache["f"][p] = fetch_funding(p)
            pickle.dump(cache, open(PERPS, "wb"))
    _S.update(ev=ev[ev["pair"].isin(need)], cache=cache)
    raw = L.load()
    btc_d = L.resample(raw["k15"]["BTCUSDT"], "1D")["close"]
    bull = (btc_d > btc_d.rolling(200).mean()).shift(1).fillna(False)
    end = pd.Timestamp(raw["k15"]["BTCUSDT"].index[-1]).normalize() - pd.Timedelta("1D")
    r7c = R9.R7C if os.path.exists(R9.R7C) else C._R7C_ALT
    others = {"e6": pd.read_csv(R4B.E6, index_col=0, parse_dates=True).iloc[:, 0],
              "X7": pd.read_csv(R9.X7, index_col=0, parse_dates=True)["pnl"],
              "R7c": pd.read_csv(r7c, index_col=0, parse_dates=True)["pnl"],
              "F1": pd.read_csv(R9.F1, index_col=0, parse_dates=True)["pnl"]}
    big = ev[ev["usd"] >= 1e6]
    res = {"n_vigente": N_TOTAL, "data_end": str(end.date()),
           "note": "IS 2022-01 → 2026-05; etiquetas eth-labels actuales (riesgo medio de look-ahead); solo Ethereum L1",
           "events": {"transfers_mm_to_cex": int(len(tr)), "with_perp_usd": int(len(ev)),
                      "ge_1M": int(len(big)), "hours_ge_1M": int(big[["pair", "hour"]].drop_duplicates().shape[0]),
                      "pairs_ge_1M": int(big["pair"].nunique()),
                      "top_mm_ge_1M": big["mm"].value_counts().head(8).to_dict(),
                      "top_pairs_ge_1M": big["pair"].value_counts().head(10).to_dict()},
           "hyp": {}}
    res["hyp"]["O8"] = C.evaluate("O8", o8, 5, ROB, raw, others, bull, end, N_TOTAL)
    json.dump(res, open(os.path.join(C.OUT, "results_5b_o8.json"), "w"), indent=1, default=str)
    print("O8", res["events"], res["hyp"]["O8"]["verdict"], res["hyp"]["O8"]["checks"], flush=True)


if __name__ == "__main__":
    try:
        main()
        open(os.path.join(C.OUT, "DONE_5b_o8"), "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
    except Exception:  # noqa: BLE001
        os.makedirs(C.OUT, exist_ok=True)
        open(os.path.join(C.OUT, "DONE_5b_o8"), "w").write("FAIL\n" + traceback.format_exc())
        raise
