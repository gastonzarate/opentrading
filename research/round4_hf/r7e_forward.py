"""Forward sombra 7E V1 (T-46/T-47): una fila por día UTC con las reglas congeladas de FROZEN_7E_V1_forward.json. @quant.

    ~/.cache/opentrading_round4/venv/bin/python research/round4_hf/r7e_forward.py --day 2026-12-01
    ~/.cache/opentrading_round4/venv/bin/python research/round4_hf/r7e_forward.py --day 2026-11-29 --out forward/dryrun

Correr el día D+1 después de las 00:15 UTC. Este archivo es solo capa de datos y contabilidad: las reglas se importan sin
cambios (run_round8.f1 vía f1_shadow.trades, r6c_run.e2/e3, r5c_run.d2, r5a_run.m7) y se verifica el sha256 de cada
archivo congelado antes de correr. Fuentes (públicas, sin credenciales):
  - klines 15m y fundingRate: fapi.binance.com (cola sobre ~/.cache/opentrading_round4/round4_data.pkl, mismo endpoint).
  - OI 5m (M7): fapi /futures/data/openInterestHist (sumOpenInterest), mismo dato que metrics de data.binance.vision,
    que publica con ~1 día de atraso. Se usa la API para cumplir el push < 24 h.
  - DVOL BTC/ETH 1h (D2): Deribit get_volatility_index_data (cola sobre r5c/dvol_*.pkl).
  - Eventos E2/E3: calendarios históricos de r6c_run.calendars() + forward/calendar_forward.csv (fijado antes del inicio).

Contabilidad (igual que el backtest): PnL diario = legs mark-to-market por día UTC de hf_lib.trades_from_signals,
dividido por 6 pares. Las posiciones abiertas al cierre de D se valúan al open de la primera barra de D+1: se agregan
barras de relleno planas a ese precio después del corte, y todo trade que entra o sale en el relleno solo aporta sus legs
de días <= D. El costo y el funding de salida caen el día de salida, como en el backtest.
"""
import argparse
import hashlib
import io
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hf_lib as L  # noqa: E402

FROZEN = json.load(open(os.path.join(HERE, "FROZEN_7E_V1_forward.json")))
for fn, h in FROZEN["code_sha256"].items():
    got = hashlib.sha256(open(os.path.join(HERE, fn), "rb").read()).hexdigest()
    if got != h:
        sys.exit(f"ABORTA: {fn} cambió (sha256 {got[:12]} != congelado {h[:12]})")

import f1_shadow as F1S  # noqa: E402
import r5a_run as A  # noqa: E402
import r5c_run as C  # noqa: E402
import r6c_run as E  # noqa: E402

CACHE = L.CACHE
FWD = os.path.join(HERE, "forward")
MEMBERS = ("F1", "E2", "E3", "D2", "M7")
PAD = {"15min": 400, "1h": 120, "4h": 110}  # > hold máximo de cada miembro (E2 96, D2 72, F1 84)
COST_STD = 0.0014


# ------------------------------------------------------------------ datos
def _tail_klines(sym, since, cutoff):
    rows, s = [], int(since.tz_localize("UTC").timestamp() * 1000)
    while True:
        b = L._get(L.FAPI, "/fapi/v1/klines", {"symbol": sym, "interval": "15m", "startTime": s, "limit": 1500})
        if not b:
            break
        rows += b
        s = b[-1][0] + 15 * 60 * 1000
        if len(b) < 1500:
            break
    df = pd.DataFrame(rows).iloc[:, [0, 1, 2, 3, 4, 5, 9]]
    df.columns = ["t", "open", "high", "low", "close", "volume", "taker_buy"]
    df["t"] = pd.to_datetime(df["t"], unit="ms")
    df = df.set_index("t").astype(float)
    return df[~df.index.duplicated()]


def _tail_funding(sym, since):
    b = L._get(L.FAPI, "/fapi/v1/fundingRate", {"symbol": sym, "startTime": int(since.tz_localize("UTC").timestamp() * 1000), "limit": 1000})
    if not b:
        return pd.Series(dtype=float)
    df = pd.DataFrame(b)
    df["t"] = pd.to_datetime(df["fundingTime"], unit="ms").dt.floor("min")
    return df.set_index("t")["fundingRate"].astype(float)


def _oi_5m(sym, t0, t1):
    rows, s = [], int(t0.tz_localize("UTC").timestamp() * 1000)
    end = int(t1.tz_localize("UTC").timestamp() * 1000)
    while s < end:
        b = L._get(L.FAPI, "/futures/data/openInterestHist", {"symbol": sym, "period": "5m", "startTime": s, "endTime": end, "limit": 500})
        if not b:
            break
        rows += b
        s = b[-1]["timestamp"] + 1
        if len(b) < 500:
            break
    df = pd.DataFrame(rows)
    df["t"] = pd.to_datetime(df["timestamp"], unit="ms")
    return df.set_index("t")["sumOpenInterest"].astype(float).rename("sum_open_interest").sort_index()


def _dvol(cur, t0, t1):
    ms = lambda t: int(t.tz_localize("UTC").timestamp() * 1000)  # noqa: E731
    rows, end = [], ms(t1)
    while True:
        res = L._get("https://www.deribit.com", "/api/v2/public/get_volatility_index_data",
                     dict(currency=cur, start_timestamp=ms(t0), end_timestamp=end, resolution=3600))["result"]
        rows += res["data"]
        if not res.get("continuation") or not res["data"]:
            break
        end = res["continuation"]
    df = pd.DataFrame(rows, columns=["ts", "open", "high", "low", "close"]).drop_duplicates("ts")
    df["t"] = pd.to_datetime(df["ts"], unit="ms")
    return df.set_index("t").sort_index()["close"].rename("dvol")


def fetch(day):
    """Datos hasta el corte D+1 00:00 (se exige la barra 15m de D+1 00:00 cerrada para valuar)."""
    cut = day + pd.Timedelta("1D")
    raw = L.load(with_oi=False)
    k15, fund, oi, p0 = {}, {}, {}, {}
    for s in L.PAIRS:
        base = raw["k15"][s]
        since = min(base.index[-1], day - pd.Timedelta("3D"))
        tail = _tail_klines(s, since, cut)
        k = pd.concat([base[base.index < since], tail])
        k = k[~k.index.duplicated(keep="last")].sort_index()
        if cut not in k.index or pd.Timestamp.now("UTC").tz_localize(None) < cut + pd.Timedelta("15min"):
            sys.exit(f"ABORTA: falta la barra 15m {cut} de {s} (correr después de {cut + pd.Timedelta('15min')} UTC)")
        p0[s] = float(k.at[cut, "open"])
        k15[s] = k[k.index < cut]
        fb = raw["funding"][s]
        ft = _tail_funding(s, day - pd.Timedelta("10D"))
        f = pd.concat([fb[fb.index < day - pd.Timedelta("10D")], ft])
        fund[s] = f[~f.index.duplicated(keep="last")].sort_index()
        fund[s] = fund[s][fund[s].index < cut]
        oi[s] = _oi_5m(s, day - pd.Timedelta("12h"), cut)
        oi[s] = oi[s][oi[s].index < cut]
    dv = {}
    for cur in ("BTC", "ETH"):
        hist = pd.read_pickle(os.path.join(C.R5C, f"dvol_{cur}.pkl"))["dvol"]
        t0 = day - pd.Timedelta("45D")
        new = _dvol(cur, t0, cut)
        d = pd.concat([hist[hist.index < t0], new])
        dv[cur] = d[~d.index.duplicated(keep="last")].sort_index()
        dv[cur] = dv[cur][dv[cur].index < cut]
    return {"k15": k15, "funding": fund, "oi": oi, "dvol": dv, "p0": p0, "cut": cut}


def archive(day, X, out):
    d = os.path.join(out, "raw", day.strftime("%Y-%m-%d"))
    os.makedirs(d, exist_ok=True)
    win = lambda x: x[(x.index >= day) & (x.index < X["cut"])]  # noqa: E731
    files = {}
    for s in L.PAIRS:
        files[f"klines15m_{s}.csv"] = win(X["k15"][s]).to_csv()
        files[f"funding_{s}.csv"] = win(X["funding"][s]).to_csv()
        files[f"oi5m_{s}.csv"] = win(X["oi"][s]).to_csv()
    for cur in ("BTC", "ETH"):
        files[f"dvol1h_{cur}.csv"] = win(X["dvol"][cur]).to_csv()
    files["open_next_day.json"] = json.dumps({"cut_utc": str(X["cut"]), "open": X["p0"]}, indent=1)
    lines = []
    for fn, txt in sorted(files.items()):
        b = txt.encode()
        open(os.path.join(d, fn), "wb").write(b)
        lines.append(f"{hashlib.sha256(b).hexdigest()}  {fn}")
    sums = ("\n".join(lines) + "\n").encode()
    open(os.path.join(d, "SHA256SUMS"), "wb").write(sums)
    return hashlib.sha256(sums).hexdigest()


# ------------------------------------------------------------------ armado de D por miembro (misma forma que cada load())
def _pad(bars, rule, price):
    idx = pd.date_range(bars.index[-1] + pd.Timedelta(rule), periods=PAD[rule], freq=rule)
    p = pd.DataFrame({"open": price, "high": price, "low": price, "close": price, "volume": 0.0, "taker_buy": 0.0}, index=idx)
    return pd.concat([bars, p])


def bars(X, rule):
    out = {}
    for s in L.PAIRS:
        b = X["k15"][s] if rule == "15min" else L.resample(X["k15"][s], rule)
        if b.index[-1] + pd.Timedelta(rule) != X["cut"]:
            sys.exit(f"ABORTA: barras {rule} de {s} no llegan al corte ({b.index[-1]})")
        out[s] = _pad(b, rule, X["p0"][s])
    return out


def events():
    ev = E.calendars()
    cf = pd.read_csv(os.path.join(FWD, "calendar_forward.csv"), parse_dates=["event_utc"])
    for k in ("fomc", "cpi"):
        ev[k] = ev[k].union(pd.DatetimeIndex(cf.loc[cf["kind"] == k, "event_utc"])).sort_values()
    return ev


def run_members(X):
    m15, h1, h4 = bars(X, "15min"), bars(X, "1h"), bars(X, "4h")
    fund = X["funding"]
    res = {}
    # F1: regla congelada con su costo maker; f1_shadow.trades fija L.COST y verifica contra run_round8.f1
    res["F1"] = F1S.trades({"h4": h4, "funding": fund}).rename(columns={"symbol": "pair"})
    res["F1"]["px_in"] = [h4[p].at[t, "open"] for p, t in zip(res["F1"]["pair"], res["F1"]["t_in"])]
    res["F1"]["px_out"] = [h4[p].at[t, "open"] for p, t in zip(res["F1"]["pair"], res["F1"]["t_out"])]
    res["F1"]["cost"] = FROZEN["members"]["F1"]["cost_rt"] * res["F1"]["w"]
    L.COST = COST_STD
    sig30 = {s: m15[s]["close"].pct_change(2).rolling(2880, min_periods=1440).std().shift(1) for s in L.PAIRS}
    DE = {"funding": fund, "m15": m15, "sig30": sig30, "ev": events(), "placebo": False}
    DD = {"funding": fund, "h1": h1, "opt": {cur: pd.DataFrame({"dvol": X["dvol"][cur][~X["dvol"][cur].index.duplicated()]
                                                                 .reindex(h1[s].index).ffill(limit=6)})
                                             for cur, s in (("BTC", "BTCUSDT"), ("ETH", "ETHUSDT"))}}
    DM = {"funding": fund, "m15": m15,
          "met15": {s: A.right_last(X["oi"][s], "15min").reindex(m15[s].index) for s in L.PAIRS}}
    spec = {"E2": (E.e2, DE, "m15"), "E3": (E.e3, DE, "m15"), "D2": (C.d2, DD, "h1"), "M7": (A.m7, DM, "m15")}
    for k, (fn, Dk, tf) in spec.items():
        p = tuple(FROZEN["members"][k]["params"])
        t = A.run_variant(Dk, fn, p, tf, L.START)
        if not t.empty:
            t["px_in"] = [Dk[tf][pp].at[x, "open"] for pp, x in zip(t["pair"], t["t_in"])]
            t["px_out"] = [Dk[tf][pp].at[x, "open"] for pp, x in zip(t["pair"], t["t_out"])]
            t["cost"] = COST_STD
        res[k] = t
    return res


def day_rows(day, X, res, sha, nota):
    cut = X["cut"]
    row, trows = {"date": day.strftime("%Y-%m-%d")}, []
    for k in MEMBERS:
        t = res[k]
        if not t.empty:
            t = t[pd.to_datetime(t["t_in"]) < cut]  # entradas en el relleno = días futuros
        d = L.daily_series(t, start=day, end=day) if not t.empty else pd.Series(0.0, index=[day])
        row[f"pnl_{k}"] = float(d.loc[day])
        row[f"ops_{k}"] = int((pd.to_datetime(t["t_in"]).dt.normalize() == day).sum()) if not t.empty else 0
        if t.empty:
            continue
        tin, tout = pd.to_datetime(t["t_in"]), pd.to_datetime(t["t_out"])
        live = t[(tin < cut) & (tout >= day)]
        for r in live.itertuples():
            closed = r.t_out < cut
            trows.append({"miembro": k, "par": r.pair, "lado": int(r.side), "ts_entrada": str(r.t_in),
                          "ts_salida": str(r.t_out) if closed else "", "px_entrada": r.px_in,
                          "px_salida": r.px_out if closed else "", "costo": round(float(r.cost), 8),
                          "funding": round(float(r.funding), 8) if closed else "",
                          "pnl_neto": round(float(r.net), 8) if closed else "",
                          "nota": ("cerrada" if closed else f"abierta al corte {day.date()}") + (f"; w={r.w:.4f}" if k == "F1" else "")})
    row["pnl_V1"] = float(np.mean([row[f"pnl_{k}"] for k in MEMBERS]))  # pesos 1/5
    row["inputs_sha256"] = sha
    row["nota"] = nota
    cols = ["date"] + [f"pnl_{k}" for k in MEMBERS] + ["pnl_V1"] + [f"ops_{k}" for k in MEMBERS] + ["inputs_sha256", "nota"]
    return {c: row[c] for c in cols}, trows


def append(out, row, trows, correccion):
    os.makedirs(out, exist_ok=True)
    dp, tp = os.path.join(out, "7E_V1_daily.csv"), os.path.join(out, "7E_V1_trades.csv")
    if os.path.exists(dp):
        prev = pd.read_csv(dp, dtype=str)
        if row["date"] in set(prev["date"]) and not correccion:
            sys.exit(f"ABORTA: {row['date']} ya está en {dp}; solo se agrega una corrección con --correccion")
    tcols = ["miembro", "par", "lado", "ts_entrada", "ts_salida", "px_entrada", "px_salida", "costo", "funding", "pnl_neto", "nota"]
    for path, rows, cols in ((dp, [row], list(row)), (tp, trows, tcols)):
        new = not os.path.exists(path) or os.path.getsize(path) == 0
        df = pd.DataFrame(rows, columns=cols)
        if correccion:
            df["nota"] = df["nota"].astype(str) + "; correccion"
        df.to_csv(path, mode="a", header=new, index=False, float_format="%.10g")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--day", required=True)
    ap.add_argument("--out", default="forward")
    ap.add_argument("--correccion", action="store_true")
    ap.add_argument("--nota", default="")
    a = ap.parse_args()
    day = pd.Timestamp(a.day)
    out = a.out if os.path.isabs(a.out) else os.path.join(HERE, a.out)
    if out == FWD and day < pd.Timestamp(FROZEN["forward_start_utc"][:10]):
        sys.exit("ABORTA: el forward oficial empieza el 2026-12-01; para probar usar --out forward/dryrun")
    X = fetch(day)
    sha = archive(day, X, out)
    res = run_members(X)
    row, trows = day_rows(day, X, res, sha, (a.nota + "; " if a.nota else "") + "OI=fapi openInterestHist")
    append(out, row, trows, a.correccion)
    print(json.dumps(row, indent=1))
    print(f"{len(trows)} filas de trades")


if __name__ == "__main__":
    main()
