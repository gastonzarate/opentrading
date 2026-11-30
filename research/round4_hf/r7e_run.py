"""Ronda 7E: cartera de débiles vivas (F1, E2, E3, D2, M7). Pre-registro PREREG_7E_ensemble.md (commit 123fbbd)."""
import json
import numpy as np
import pandas as pd
import hf_lib as L
import r5a_run as A
import run_round4b as R4B

N_TOTAL, N_ROUND = 655, 2
IS0, IS1 = pd.Timestamp("2021-04-01"), pd.Timestamp("2026-05-31")
MEM = {"F1": "daily_8_F1", "E2": "daily_6C_E2_IS", "E3": "daily_6C_E3_IS", "D2": "daily_5C_D2_IS", "M7": "daily_5A_M7_IS"}
OPS = {"F1": 24.9, "E2": 0.91, "E3": 1.36, "D2": 2.2, "M7": 1.4}


def main():
    S = pd.DataFrame({k: pd.read_csv(f"out/{v}.csv", index_col=0, parse_dates=True).iloc[:, 0] for k, v in MEM.items()})
    S = S.loc[IS0:IS1].fillna(0.0)
    v1 = S.mean(axis=1)
    sig = S.where(S != 0).rolling(180, min_periods=30).std().shift(1)
    w = (1 / sig).resample("MS").first().reindex(S.index, method="ffill")
    w = w.fillna(w.mean()).fillna(1.0)
    w = w.div(w.sum(axis=1), axis=0)
    v2 = (S * w).sum(axis=1)
    v2 = v2 * (v1.std() / v2.std())
    D = L.load(with_oi=False)
    btc_d = L.resample(D["k15"]["BTCUSDT"], "1D")["close"]
    bull = (btc_d > btc_d.rolling(200).mean()).shift(1).fillna(False)
    e6 = pd.read_csv(R4B.E6, index_col=0, parse_dates=True).iloc[:, 0]
    out = {"n_total": N_TOTAL, "members": list(MEM), "corr_members": S.corr().round(3).to_dict(),
           "sr_members": {k: round(L.sharpe(S[k]), 3) for k in S}, "ops_week_sum": round(sum(OPS.values()), 2), "var": {}}
    for name, d in (("V1", v1), ("V2", v2)):
        o = e6.reindex(d.index).fillna(0)
        bm = bull.reindex(d.index).fillna(False).astype(bool)
        tot = float(d.sum())
        out["var"][name] = {
            "sharpe": round(L.sharpe(d), 3), "pnl_pct": round(tot * 100, 2), "maxdd_pct": round(L.max_dd(d) * 100, 2),
            "pnl_by_year_pct": {int(y): round(float(x * 100), 2) for y, x in d.groupby(d.index.year).sum().items()},
            "bull_pct": round(float(d[bm].sum() * 100), 2), "bear_pct": round(float(d[~bm].sum() * 100), 2),
            "corr_e6": round(float(d.corr(o)), 3), "top5_share": round(float(d.nlargest(5).sum() / tot), 3) if tot > 0 else None,
            f"dsr_N{N_TOTAL}": A.VD.dsr(d, N_TOTAL), f"dsr_N{N_ROUND}": A.VD.dsr(d, N_ROUND),
            "sharpe_h1": round(L.sharpe(d[: len(d) // 2]), 3), "sharpe_h2": round(L.sharpe(d[len(d) // 2:]), 3)}
        d.to_frame("pnl").to_csv(f"out/daily_7E_{name}_IS.csv")
    json.dump(out, open("out/results_7E.json", "w"), indent=1, default=str)
    print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
