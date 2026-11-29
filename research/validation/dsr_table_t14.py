"""T-14: DSR v2 (CRITERIO §2.1) de X7 y X2 de la ronda 5. N = 390 (T-11) + 32 (ronda 5, sin series → bruto)."""
import json
import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from dsr import dsr  # noqa: E402

R5 = os.environ.get("R5_OUT", "/Users/gaston/orca/workspaces/opentrading/round5-xs/research/round5_xs/out")
N = 390 + 32
IS0, IS1, OOS0 = "2020-01-01", "2026-05-31", "2026-06-01"

d = {k: pd.read_csv(os.path.join(R5, f"daily_{k}.csv"), index_col=0, parse_dates=True)["pnl"] for k in ("X7", "X2")}
e6 = pd.read_csv(os.path.join(HERE, "out", "exploit6_daily_returns.csv"), index_col=0, parse_dates=True)["ret"]
out = {"n": N, "n_bruto": 501 + 32, "candidates": {}}
for k, s in d.items():
    is_ = s[(s.index >= IS0) & (s.index <= IS1)]
    r = dsr(is_, N)
    r = {a: (float(b) if hasattr(b, "item") else b) for a, b in r.items()}
    r["corr_exploit6_is"] = round(float(is_.corr(e6.reindex(is_.index).fillna(0))), 3)
    out["candidates"][k] = r
x7, x2 = d["X7"], d["X2"]
out["corr_X7_X2_is"] = round(float(x7[(x7.index <= IS1)].corr(x2[(x2.index <= IS1)])), 3)
out["corr_X7_X2_oos"] = round(float(x7[x7.index >= OOS0].corr(x2[x2.index >= OOS0])), 3)
print(json.dumps(out, indent=1))
with open(os.path.join(HERE, "out", "dsr_v2_t14.json"), "w") as f:
    json.dump(out, f, indent=1)
