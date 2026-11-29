"""Ronda 9b (T-37): A4 listado KRW en Upbit y A5 listado spot en Binance de un token con perp USDT-M (PREREG_9b.md §A4-A5).

    cd research/round4_hf && ~/.cache/opentrading_round4/venv/bin/python ../round9b_alt/run_9b_listings.py A4|A5

Regla única: long del perp en la apertura de la primera vela 15m que abre >= aviso + 15 min, salida en la apertura 96 velas
después (24 h). 1/5 del capital por evento (sin tope de concurrencia). Hora point-in-time: Upbit `first_listed_at`, Binance
`releaseDate` del CMS. Perp elegible si su onboardDate (fapi exchangeInfo) es >= 1 día anterior al aviso.
Sesgo conocido: exchangeInfo solo trae perps vigentes; los ya deslistados quedan afuera (supervivencia, a favor de la regla).
"""
import json
import os
import re
import sys
import time
import traceback
import urllib.request

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "round4_hf"))
import hf_lib as L  # noqa: E402
import run_round4b as R4B  # noqa: E402
import run_round5hf as R5  # noqa: E402
import run_round9 as R9  # noqa: E402
R9.F1 = R9.F1 if os.path.exists(R9.F1) else "/Users/gaston/.cache/opentrading_round9/wt/research/round4_hf/out/daily_8_F1.csv"

OUT = os.path.join(HERE, "out")
DATA = os.path.expanduser("~/.cache/opentrading_round9b_alt/data")
N_BEFORE = 531         # vigente tras A3
N_REGISTRY = 32
SIZE = 0.2
SKIP = {"KRW", "BTC", "USDT", "USDC", "ETH", "BNB", "FDUSD", "TRY", "EUR", "BRL"}


def get(url):
    for i in range(6):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30))
        except Exception:  # noqa: BLE001
            time.sleep(2 * (i + 1))
    return None


def perps():
    info = json.load(open(os.path.join(DATA, "fapi_info.json")))
    m = {}
    for s in info["symbols"]:
        if s.get("contractType") == "PERPETUAL" and s.get("quoteAsset") == "USDT":
            base = re.sub(r"^1000+", "", s["baseAsset"]).replace("1M", "") if s["baseAsset"].startswith(("1000", "1M")) else s["baseAsset"]
            m.setdefault(base, (s["symbol"], s["onboardDate"]))
    return m


def events_upbit():
    ev = []
    for n in json.load(open(os.path.join(DATA, "upbit_notices.json"))):
        t = n["title"]
        if "KRW" not in t or not ("추가" in t or "신규 거래지원" in t):
            continue
        ts = pd.Timestamp(n["first_listed_at"]).tz_convert("UTC").tz_localize(None)
        for grp in re.findall(r"\(([A-Z0-9][A-Z0-9 ,]*)\)", t):
            for tk in [x.strip() for x in grp.split(",")]:
                if tk and tk not in SKIP:
                    ev.append((ts, tk, t))
    return ev


def events_binance():
    ev = []
    for a in json.load(open(os.path.join(DATA, "binance_cms48.json"))):
        t = a["title"]
        if not t.startswith("Binance Will List") or "Futures" in t:
            continue
        ts = pd.Timestamp(a["releaseDate"], unit="ms")
        for grp in re.findall(r"\(([A-Z0-9][A-Z0-9 ,]*)\)", t):
            for tk in [x.strip() for x in grp.split(",")]:
                if tk and tk not in SKIP:
                    ev.append((ts, tk, t))
    return ev


def trade(sym, ts, hold=96, delay="15min"):
    entry = (ts + pd.Timedelta(delay)).ceil("15min")
    ms = int(entry.value // 10**6)
    k = get(f"https://fapi.binance.com/fapi/v1/klines?symbol={sym}&interval=15m&startTime={ms}&limit={max(hold, 120) + 1}")
    if not k or len(k) <= hold or int(k[0][0]) != ms:
        return None
    df = pd.DataFrame([[int(r[0]), float(r[1]), float(r[4])] for r in k], columns=["t", "open", "close"])
    df["t"] = pd.to_datetime(df["t"], unit="ms")
    f = get(f"https://fapi.binance.com/fapi/v1/fundingRate?symbol={sym}&startTime={ms}&endTime={ms + hold * 900000 - 1}&limit=100") or []
    return {"sym": sym, "t_in": entry, "path": df, "fund": [(pd.Timestamp(int(x["fundingTime"]), unit="ms"), float(x["fundingRate"])) for x in f]}


def build(raw_tr, hold, cost):
    """Trades y serie diaria MTM (capital = 1; cada evento usa SIZE)."""
    rows, contrib = [], []
    for r in raw_tr:
        p = r["path"].iloc[: hold + 1]
        e, x = p["open"].iloc[0], p["open"].iloc[hold]
        fund = sum(fr for ft, fr in r["fund"] if ft < p["t"].iloc[hold])
        gross = x / e - 1
        rows.append({"pair": r["sym"], "t_in": r["t_in"], "gross": gross, "funding": fund, "net": gross - cost - fund})
        # MTM: valor al cierre de cada día UTC
        v = pd.Series(np.r_[p["close"].iloc[:hold].to_numpy(), x] / e, index=list(p["t"].iloc[1: hold + 1]) + [p["t"].iloc[hold] + pd.Timedelta("1ns")])
        dv = v.groupby(v.index.normalize()).last()
        dv = dv.diff().fillna(dv.iloc[0] - 1)
        dv.iloc[0] -= cost / 2
        dv.iloc[-1] -= cost / 2
        for ft, fr in r["fund"]:
            if ft < p["t"].iloc[hold] and ft.normalize() in dv.index:
                dv.loc[ft.normalize()] -= fr
        contrib.append(dv * SIZE)
    t = pd.DataFrame(rows).sort_values("t_in").reset_index(drop=True)
    d = pd.concat(contrib, axis=1).sum(axis=1).groupby(level=0).sum() if contrib else pd.Series(dtype=float)
    return t, d


def main(hyp):
    os.makedirs(OUT, exist_ok=True)
    pm = perps()
    ev = events_upbit() if hyp == "A4" else events_binance()
    seen, el = set(), []
    for ts, tk, title in sorted(ev):
        if tk in seen:
            continue
        seen.add(tk)
        if tk in pm and pm[tk][1] <= ts.value // 10**6 - 86400000:
            el.append((ts, tk, pm[tk][0], title))
    print(hyp, "eventos", len(ev), "tickers únicos", len(seen), "con perp previo", len(el), flush=True)
    cache = os.path.join(DATA, f"listing_paths_{hyp}.pkl")
    if os.path.exists(cache):
        raw_by = pd.read_pickle(cache)
    else:
        raw_by = {}
        for ts, tk, sym, _ in el:
            for dl in ("15min",):
                r = trade(sym, ts, hold=116, delay=dl)
                if r:
                    raw_by[(sym, ts)] = r
            time.sleep(0.15)
        pd.to_pickle(raw_by, cache)
    raw_tr = list(raw_by.values())
    raw = L.load()
    btc_d = L.resample(raw["k15"]["BTCUSDT"], "1D")["close"]
    bull = (btc_d > btc_d.rolling(200).mean()).shift(1).fillna(False)
    end = pd.Timestamp(raw["k15"]["BTCUSDT"].index[-1]).normalize() - pd.Timedelta("1D")
    others = {"e6": pd.read_csv(R4B.E6, index_col=0, parse_dates=True).iloc[:, 0],
              "X7": pd.read_csv(R9.X7, index_col=0, parse_dates=True)["pnl"],
              "R7c": pd.read_csv(R9.R7C, index_col=0, parse_dates=True)["pnl"],
              "F1": pd.read_csv(R9.F1, index_col=0, parse_dates=True)["pnl"]}
    n_tot = N_BEFORE + (1 if hyp == "A4" else 2)
    first = min(r["t_in"] for r in raw_tr).normalize() if raw_tr else L.START

    def ser(tr, hold, cost, s, e):
        sub = [r for r in tr if s <= r["t_in"] <= e + pd.Timedelta("1D")]
        if not sub:
            return pd.DataFrame(columns=["pair", "t_in", "gross", "funding", "net"]), pd.Series(0.0, index=pd.date_range(s, e))
        t, d = build(sub, hold, cost)
        return t, d.reindex(pd.date_range(s.normalize(), e), fill_value=0.0)

    res = {"hyp": hyp, "n_vigente": n_tot, "n_registry": N_REGISTRY, "data_end": str(end.date()),
           "events_raw": len(ev), "tickers": len(seen), "eligible": len(el), "with_klines": len(raw_tr),
           "first_trade": str(first.date()),
           "events": [{"t": str(a), "tk": b, "sym": c, "title": d} for a, b, c, d in el]}
    is_tr = [r for r in raw_tr if r["t_in"] < L.OOS_START]
    r = {}
    for ck, cost in (("c014", 0.0014), ("maker", 0.00075), ("x2", 0.0028)):
        t, d = ser(is_tr, 96, cost, first, R5.IS_END)
        rc = {"is": R9.stats(t, d) if len(t) else {"trades": 0}}
        if len(t):
            rc["is"]["ops_week"] = round(len(t) / (len(d) / 7), 3)
            mid = d.index[len(d) // 2]
            rc["halves_active"] = {"mid": str(mid.date()), "h1_pnl": round(float(d[d.index < mid].sum() * 100), 2),
                                   "h2_pnl": round(float(d[d.index >= mid].sum() * 100), 2)}
        if ck == "c014" and len(t):
            wd = d[d.index >= R5.WF_START]
            rc["wf"] = {"sharpe": round(L.sharpe(wd), 3), "pnl_pct": round(float(wd.sum() * 100), 2),
                        "note": "regla sin parámetros estimados: WF 730/182 = misma regla en cada segmento 2022→IS_END"}
            rc["dsr_v2_n_vigente"] = R9.VD.dsr(d, n_tot)
            rc["dsr_v2_n_registry"] = R9.VD.dsr(d, N_REGISTRY)
            rc["corr"] = {k: R9.corr(d, oo) for k, oo in others.items()}
            bm = bull.reindex(d.index).fillna(False).astype(bool)
            tb = t[~bull.reindex(pd.to_datetime(t["t_in"]).dt.normalize()).fillna(False).astype(bool).to_numpy()]
            rc["bear"] = {"pnl_pct": round(float(d[~bm].sum() * 100), 2), "trades": int(len(tb)),
                          "ops_week": round(len(tb) / max(1e-9, (~bm).sum() / 7), 3),
                          "net_pct_trade": round(float(tb["net"].mean() * 100), 4) if len(tb) else None}
            rc["pnl_bull_pct"] = round(float(d[bm].sum() * 100), 2)
            rc["median_net_pct"] = round(float(t["net"].median() * 100), 4)
            rc["top5_share_of_gross"] = round(float(t["gross"].nlargest(5).sum() / t["gross"].sum()), 3) if t["gross"].sum() else None
            oos = [x for x in raw_tr if x["t_in"] >= L.OOS_START]
            to, do = ser(oos, 96, cost, L.OOS_START, end)
            rc["oos"] = {"trades": int(len(to)), "net_pct_trade": round(float(to["net"].mean() * 100), 4) if len(to) else None,
                         "pnl_pct": round(float(do.sum() * 100), 2), "sharpe": round(L.sharpe(do), 3)}
            rc["ops_week_last90"] = round(sum(1 for x in raw_tr if x["t_in"] >= end - pd.Timedelta("90D")) / (90 / 7), 3)
            rob = {}
            for lab, h in (("hold=77", 77), ("hold=115", 115)):
                tr_, dr_ = ser(is_tr, h, cost, first, R5.IS_END)
                rob[lab] = {"sharpe": round(L.sharpe(dr_), 3), "net_pct_trade": round(float(tr_["net"].mean() * 100), 4), "trades": int(len(tr_))}
            rc["robust"] = rob
            _, dall = ser(raw_tr, 96, cost, first, end)
            dall.to_csv(os.path.join(OUT, f"daily_9b_{hyp}.csv"), header=["pnl"])
            t.to_csv(os.path.join(OUT, f"trades_9b_{hyp}.csv"), index=False)
        r[ck] = rc
        print(hyp, ck, rc["is"], rc.get("wf"), flush=True)
    m, x2 = r["c014"], r["x2"]
    if m["is"].get("trades", 0) == 0:
        r["verdict"] = "sin datos"
    else:
        ok = {"trades>=100": m["is"]["trades"] >= 100, "pnl>0": m["is"]["pnl_pct"] > 0,
              "halves>0": m["halves_active"]["h1_pnl"] > 0 and m["halves_active"]["h2_pnl"] > 0,
              "wf>=0.5": m["wf"]["sharpe"] >= 0.5 and m["wf"]["pnl_pct"] > 0,
              "x2>=0": x2["is"]["pnl_pct"] >= 0,
              "dsr_v2>=0.50": m["dsr_v2_n_vigente"]["dsr"] >= 0.50,
              "ops_last90>=2": m["ops_week_last90"] >= 2,
              "corr<0.5": all(v is None or v < 0.5 for v in m["corr"].values())}
        r["checks"] = ok
        r["candidate_5_1"] = all(ok.values())
        refuted = m["wf"]["sharpe"] <= 0 or x2["is"]["pnl_pct"] < 0
        r["verdict"] = "edge" if r["candidate_5_1"] else ("refutada" if refuted else "débil")
    res["result"] = r
    json.dump(res, open(os.path.join(OUT, f"results_9b_{hyp.lower()}.json"), "w"), indent=1, default=str)
    print(json.dumps({"verdict": r["verdict"], "checks": r.get("checks")}, ensure_ascii=False))


if __name__ == "__main__":
    hyp = sys.argv[1]
    try:
        main(hyp)
        open(os.path.join(OUT, f"DONE_9b_{hyp.lower()}"), "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
    except Exception:  # noqa: BLE001
        os.makedirs(OUT, exist_ok=True)
        open(os.path.join(OUT, f"DONE_9b_{hyp.lower()}"), "w").write("FAIL\n" + traceback.format_exc())
        raise
