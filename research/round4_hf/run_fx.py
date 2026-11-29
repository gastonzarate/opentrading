"""Ronda 4 · extremos de funding por perp (PREREG_fx.md, N = 8; N ronda 4 = 145). @investigacion.

    python research/round4_hf/run_fx.py

Reusa la caché y el universo de 4c (run_round4c.load / universe_mask). No baja datos si la caché existe.
Salida: out/results_fx.json, out/FX_best_trades.csv, out/DONE_fx (también si falla, con el traceback).
"""
import json
import os
import traceback

import numpy as np
import pandas as pd

import hf_lib as L
import run_round4b as R4B
import run_round4c as R4C

OUT = R4C.OUT
N_FX, N_ROUND = 8, 145
W = 25
GRID = [("long", th, h) for th in (0.0003, 0.0005, 0.0010) for h in (24, 48)] + [("short", 0.0010, h) for h in (24, 48)]


def r8(f):
    """Funding normalizado a 8 h según el intervalo real entre cobros (1-8 h)."""
    iv = f.index.to_series().diff().dt.total_seconds().div(3600).clip(1, 8).fillna(8)
    return f * 8 / iv


def signals(D, side, th, h):
    for s, b in D["h1"].items():
        f = D["funding"].get(s)
        if f is None or not len(f) or not len(b):
            continue
        x = r8(f)
        ev = x[x <= -th] if side == "long" else x[x >= th]
        sig = np.zeros(len(b), dtype=int)
        pos = b.index.get_indexer(ev.index - pd.Timedelta("1h"))  # barra que cierra en el cobro T
        pos = pos[pos >= 0]
        sig[pos] = 1 if side == "long" else -1
        yield s, b, R4C.masked(D, s, b, sig), h


def run(D, params):
    parts = []
    for s, b, sig, hold in signals(D, *params):
        t = L.trades_from_signals(b, sig, hold, D["funding"][s])
        if len(t):
            t["sym"] = s
            parts.append(t)
    t = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=["t_in", "t_out", "side", "gross", "funding", "net", "legs", "sym"])
    return t.sort_values("t_in").reset_index(drop=True) if len(t) else t


def main():
    os.makedirs(OUT, exist_ok=True)
    D = R4C.load()
    D["umask"] = R4C.universe_mask(D)
    R4C.set_weight(W)
    end = pd.Timestamp.now("UTC").tz_localize(None).normalize()
    is_end = L.OOS_START - pd.Timedelta("1D")
    mid = L.START + (L.OOS_START - L.START) / 2
    e6 = pd.read_csv(R4B.E6, index_col=0, parse_dates=True).iloc[:, 0]
    rows = []
    for p in GRID:
        t = run(D, p)
        m = L.summarize(t[t["t_in"] < L.OOS_START], end=is_end)
        rows.append({"params": list(p), "is": m, "_t": t})
        print(p, m, flush=True)
    sd = float(np.std([r["is"]["sharpe"] / np.sqrt(365) for r in rows]))
    best = max(rows, key=lambda r: r["is"]["sharpe"])
    t = best["_t"]
    t_is, t_oos = t[t["t_in"] < L.OOS_START], t[t["t_in"] >= L.OOS_START]
    d_is, d_full = L.daily_series(t_is, end=is_end), L.daily_series(t)
    wf_t, segs = R4C.wf(rows, end)
    wfs = pd.Timestamp("2022-01-01")
    conc = 0
    if len(t_is):
        ev = pd.concat([pd.Series(1, index=t_is["t_in"]), pd.Series(-1, index=t_is["t_out"])]).sort_index()
        conc = int(ev.cumsum().max())
    top2 = t_is["net"].nlargest(2).index
    res = {
        "fetched_at": D["fetched_at"], "n_fx": N_FX, "n_round": N_ROUND, "weight_1_over": W,
        "grid": [{"params": r["params"], **r["is"]} for r in rows],
        "best_params": best["params"], "is": best["is"],
        "h1": L.summarize(t_is[t_is["t_in"] < mid], end=mid),
        "h2": L.summarize(t_is[t_is["t_in"] >= mid], start=mid.normalize(), end=is_end),
        "is_cost_x2_pnl_pct": round(float(L.daily_series(t_is, cost_mult=2, end=is_end).sum() * 100), 2),
        "is_pnl_ex_top2_pct": round(float(t_is.drop(top2)["net"].sum() * 100 / W), 2),
        "grid_sign_positive": int(sum(r["is"]["pnl_port_pct"] > 0 for r in rows)),
        "mean_funding_pct": round(float(t_is["funding"].mean() * 100), 4) if len(t_is) else None,
        "max_concurrent": conc,
        "years_is_pnl_pct": {str(y): round(float(g["net"].sum() * 100 / W), 2) for y, g in t_is.groupby(pd.to_datetime(t_is["t_in"]).dt.year)},
        "top_symbols_is": t_is["sym"].value_counts().head(10).to_dict(),
        "oos": L.summarize(t_oos, start=L.OOS_START),
        "wf_full": L.summarize(wf_t, start=wfs),
        "wf_cut_2026_05_31": L.summarize(wf_t[wf_t["t_in"] < L.OOS_START], start=wfs, end=is_end),
        "wf_segments": segs,
        "corr_exploit6": round(float(d_full.corr(e6.reindex(d_full.index).fillna(0))), 3),
        "dsr_n8": round(L.deflated_sharpe(d_is, sd, N_FX), 3),
        "dsr_n145": round(L.deflated_sharpe(d_is, sd, N_ROUND), 3),
    }
    json.dump(res, open(os.path.join(OUT, "results_fx.json"), "w"), indent=1, default=str)
    t.drop(columns="legs").to_csv(os.path.join(OUT, "FX_best_trades.csv"), index=False)
    open(os.path.join(OUT, "DONE_fx"), "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
    print(json.dumps({k: v for k, v in res.items() if k != "wf_segments"}, indent=1, default=str))


if __name__ == "__main__":
    try:
        main()
    except Exception:  # noqa: BLE001
        open(os.path.join(OUT, "DONE_fx"), "w").write("FAIL\n" + traceback.format_exc())
        raise
