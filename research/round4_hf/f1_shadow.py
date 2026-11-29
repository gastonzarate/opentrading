"""F1 TSMOM (ronda 8b, T-31) congelada para simulación (T-33). @quant.

Regla exacta = `run_round8.f1(D, a=0.5)` con costo maker 0,075 % RT. Este archivo NO cambia la regla: la importa,
le agrega el símbolo a cada trade y comprueba que el resultado es idéntico al de run_round8.

    ~/.cache/opentrading_round4/venv/bin/python research/round4_hf/f1_shadow.py --day 2026-11-27
    ~/.cache/opentrading_round4/venv/bin/python research/round4_hf/f1_shadow.py --export
    ~/.cache/opentrading_round4/venv/bin/python research/round4_hf/f1_shadow.py --source api --day 2026-11-29

--source cache : datos exactos del backtest (~/.cache/opentrading_round4/round4_data.pkl, 15m → 4h).
--source api   : klines 4h + fundingRate de fapi desde 2020-01-01 (para seguir la sombra día a día).
--day D        : JSON con la señal de cada cierre 4h del día D, las posiciones objetivo vigentes en cada
                 barra 4h del día y el retorno diario de la sombra (cartera y por par) en fracción del capital.
--export       : out/f1_paper_trades.csv, out/f1_paper_daily.csv y chequeo contra out/daily_8_F1.csv.
"""
import argparse
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hf_lib as L  # noqa: E402
import run_round8 as R8  # noqa: E402

A = 0.5                 # umbral elegido en IS (PREREG_8: a ∈ {0,5; 1,0}); congelado
COST_RT = 0.00075       # maker medido en T-19 (post-only + persecución taker a 5 min)
HORIZONS = (6, 18, 42, 84)  # barras 4h = 1, 3, 7, 14 días
VOL_BARS, VOL_TARGET, W_CAP, MAX_HOLD = 180, 0.02, 2.0, 84
OUT = R8.OUT


def load_api():
    """klines 4h (solo barras cerradas) + funding desde 2020-01-01, misma forma que el pickle del backtest."""
    start = int(L.START.tz_localize("UTC").timestamp() * 1000)
    h4, fund = {}, {}
    for s in L.PAIRS:
        rows, t = [], start
        while True:
            b = L._get(L.FAPI, "/fapi/v1/klines", {"symbol": s, "interval": "4h", "startTime": t, "limit": 1500})
            if not b:
                break
            rows += b
            t = b[-1][0] + 4 * 3600 * 1000
            if len(b) < 1500:
                break
        df = pd.DataFrame(rows).iloc[:, [0, 1, 2, 3, 4, 5, 6, 9]]
        df.columns = ["t", "open", "high", "low", "close", "volume", "close_time", "taker_buy"]
        now_ms = pd.Timestamp.now("UTC").timestamp() * 1000
        df = df[df["close_time"] < now_ms].drop(columns="close_time")  # descarta la barra en formación
        df["t"] = pd.to_datetime(df["t"], unit="ms")
        h4[s] = df.set_index("t").astype(float)
        h4[s] = h4[s][~h4[s].index.duplicated()]
        fund[s] = L.fetch_funding(s)
    return {"h4": h4, "funding": fund}


def load_cache():
    raw = L.load()
    return {"funding": raw["funding"], "h4": {s: L.resample(raw["k15"][s], "4h") for s in L.PAIRS}}


def signal_frame(b):
    """Diagnóstico por barra (decidido al CIERRE de la barra con índice t): score, vol diaria 30 d, peso candidato."""
    c = b["close"]
    sc = sum(np.sign(c / c.shift(n) - 1) for n in HORIZONS) / 4
    vol = np.log(c).diff().rolling(VOL_BARS).std() * np.sqrt(6)
    w = np.minimum(W_CAP, VOL_TARGET / vol).fillna(0)
    want = np.where(sc >= A, 1, np.where(sc <= -A, -1, 0))
    want[np.isnan(sc.to_numpy()) | (w.to_numpy() == 0)] = 0
    return pd.DataFrame({"close": c, "score": sc, "vol_d30": vol, "w_candidate": w, "want": want})


def state_machine(b):
    """Implementación causal de referencia para @ejecucion (reproduce los trades del backtest 1:1, se verifica).

    Al CIERRE de cada barra 4h i (con want/w de signal_frame):
      - en posición: held += 1; si want[i] != lado o held >= 84 -> cerrar en el open de i+1 y NO evaluar
        entrada en esta misma barra (queda plano al menos la barra i+1 entera);
      - plano: si want[i] != 0 -> abrir lado want[i] con peso w_candidate[i] (fijo hasta salir) en el open de i+1.
    Devuelve (trades cerrados, posición abierta o None)."""
    f = signal_frame(b)
    idx, want, w = b.index, f["want"].to_numpy(), f["w_candidate"].to_numpy()
    pos, held, wt, e, done = 0, 0, 0.0, None, []
    for i in range(len(b)):
        if pos != 0:
            held += 1
            if want[i] != pos or held >= MAX_HOLD:
                done.append((idx[e] if e < len(idx) else None, idx[i + 1] if i + 1 < len(idx) else idx[i] + pd.Timedelta("4h"), pos, wt))
                pos = 0
            continue
        if want[i] != 0:
            pos, wt, e, held = int(want[i]), float(w[i]), i + 1, 0
    open_ = None
    if pos != 0:
        open_ = {"side": pos, "w": wt, "t_in": str(idx[e] if e < len(idx) else idx[-1] + pd.Timedelta("4h")),
                 "bars_held": held, "forced_exit_open_utc": str(idx[e - 1] + pd.Timedelta(hours=4 * (MAX_HOLD + 1)))}
    return done, open_


def check_state_machine(D, t):
    for s in L.PAIRS:
        done, _ = state_machine(D["h4"][s])
        last = D["h4"][s].index[-1]
        mine = {(str(a), str(b_), int(c), round(d, 9)) for a, b_, c, d in done if b_ <= last}
        ref = {(str(r.t_in), str(r.t_out), int(r.side), round(float(r.w), 9)) for r in t[t["symbol"] == s].itertuples()}
        assert mine == ref, f"state_machine != backtest en {s}: {len(mine ^ ref)} diferencias"
    return True


def trades(D):
    """Trades de F1 con símbolo. Idéntico a run_round8.f1(D, A) (se verifica)."""
    L.COST = COST_RT
    ref = R8.f1(D, A)
    per = []
    # run_round8.f1 itera L.PAIRS en orden; se reconstruye el símbolo corriendo par por par con la misma función
    saved = L.PAIRS
    try:
        for s in saved:
            L.PAIRS = (s,)
            t = R8.f1(D, A)
            t["symbol"] = s
            per.append(t)
    finally:
        L.PAIRS = saved
    t = pd.concat(per, ignore_index=True)
    assert len(t) == len(ref) and np.allclose(t["net"].to_numpy(), ref["net"].to_numpy()), "no reproduce run_round8.f1"
    t["t_in"], t["t_out"] = pd.to_datetime(t["t_in"]), pd.to_datetime(t["t_out"])
    return t


def daily(t, end):
    port = L.daily_series(t, start=L.START, end=end)
    by = {s: L.daily_series(t[t["symbol"] == s], start=L.START, end=end) for s in L.PAIRS}
    return port, pd.DataFrame(by)


def positions_at(sm, ts):
    """Posición vigente durante la barra 4h que abre en ts: {par: peso con signo sobre la porción del par (capital/6)}.
    sm = {par: (trades cerrados, abierta)} de state_machine (incluye la posición abierta, que el backtest no cuenta)."""
    pos = {s: 0.0 for s in L.PAIRS}
    for s, (done, op) in sm.items():
        for a, b_, side, w in done:
            if a <= ts < b_:
                pos[s] = round(side * w, 6)
        if op and pd.Timestamp(op["t_in"]) <= ts:
            pos[s] = round(op["side"] * op["w"], 6)
    return pos


def day_report(D, t, day):
    day = pd.Timestamp(day).normalize()
    end = max(day, pd.Timestamp(max(D["h4"][s].index[-1] for s in L.PAIRS)).normalize())
    port, by = daily(t, end)
    slots = pd.date_range(day, day + pd.Timedelta("20h"), freq="4h")
    sig = {s: signal_frame(D["h4"][s]) for s in L.PAIRS}
    sm = {s: state_machine(D["h4"][s]) for s in L.PAIRS}
    out = {"day": str(day.date()), "rule": {"a": A, "cost_rt": COST_RT, "horizons_bars": HORIZONS,
                                               "vol_target_d": VOL_TARGET, "w_cap": W_CAP, "max_hold_bars": MAX_HOLD},
           "slots": []}
    for ts in slots:
        prev = ts - pd.Timedelta("4h")  # barra cuyo cierre (= ts) decide lo que se ejecuta en el open ts
        p = positions_at(sm, ts)
        row = {"open_utc": str(ts), "target_w_sleeve": p,
               "target_notional_frac_capital": {k: round(v / 6, 6) for k, v in p.items()},
               "signal_at_close_of_prev_bar": {}}
        for s in L.PAIRS:
            f = sig[s]
            if prev in f.index:
                r = f.loc[prev]
                row["signal_at_close_of_prev_bar"][s] = {"score": None if pd.isna(r["score"]) else float(r["score"]),
                                                         "vol_d30": None if pd.isna(r["vol_d30"]) else round(float(r["vol_d30"]), 6),
                                                         "w_candidate": round(float(r["w_candidate"]), 6),
                                                         "want": int(r["want"])}
        out["slots"].append(row)
    ev = t[(t["t_in"].dt.normalize() == day) | (t["t_out"].dt.normalize() == day)]
    out["entries_exits"] = [{"symbol": r.symbol, "side": int(r.side), "w": round(float(r.w), 6), "t_in": str(r.t_in),
                             "t_out": str(r.t_out) if r.t_out <= end + pd.Timedelta("1D") else None}
                            for r in ev.itertuples()]
    pending = [s for s, (done, op) in sm.items()
               if op and pd.Timestamp(op["t_in"]).normalize() <= day]
    out["open_positions_now"] = {s: op for s, (done, op) in sm.items() if op}
    out["shadow_return"] = {"final": not pending, "pairs_with_open_trade": pending,"portfolio": float(port.get(day, np.nan)),
                            "by_pair": {s: float(by[s].get(day, np.nan)) for s in L.PAIRS},
                            "note": "fracción del capital de referencia, sumado (no compuesto); incluye costo y funding. "
                                    "El backtest solo cuenta trades cerrados: si final=false, falta el MTM de los pares "
                                    "con trade abierto y el número cambia cuando cierren (máx. 14 d)"}
    last_bar = {s: str(D["h4"][s].index[-1]) for s in L.PAIRS}
    out["data_last_bar_open_utc"] = last_bar
    return out


def export(D, t):
    end = pd.Timestamp(max(D["h4"][s].index[-1] for s in L.PAIRS)).normalize() - pd.Timedelta("1D")
    port, by = daily(t, end)
    tt = t.drop(columns=["legs"]).copy()
    tt["pnl_frac_capital"] = tt["net"] / 6
    tt.to_csv(os.path.join(OUT, "f1_paper_trades.csv"), index=False)
    d = by.copy()
    d.insert(0, "pnl", port)
    d.index.name = "fecha"
    d.to_csv(os.path.join(OUT, "f1_paper_daily.csv"))
    ref = pd.read_csv(os.path.join(OUT, "daily_8_F1.csv"), index_col=0, parse_dates=True)["pnl"]
    common = ref.index.intersection(port.index)
    diff = float((ref.loc[common] - port.loc[common]).abs().max())
    print(json.dumps({"trades": len(t), "days": len(port), "end": str(end.date()),
                      "max_abs_diff_vs_daily_8_F1": diff,
                      "is_sharpe": round(L.sharpe(port[port.index <= pd.Timestamp("2026-05-31")]), 3)}))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", choices=("cache", "api"), default="cache")
    ap.add_argument("--day")
    ap.add_argument("--export", action="store_true")
    a = ap.parse_args()
    D = load_cache() if a.source == "cache" else load_api()
    t = trades(D)
    check_state_machine(D, t)
    if a.export:
        export(D, t)
    if a.day:
        print(json.dumps(day_report(D, t, a.day), indent=1))


if __name__ == "__main__":
    main()
