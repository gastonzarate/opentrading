"""Familia Investigación #26b · CONTEO de episodios (sin retornos hacia adelante) antes de pre-registrar.
Episodio: día t con share_t = artículos_t / total_t ≥ 3 × mediana de share en [t−60, t−1] (≥ 40 obs), artículos_t ≥ 5,
y retorno del perp cubierto con β·BTC (β 60 d) del mismo día |r_t| < 1 desvío de 60 d (la noticia no se pagó en el precio).
Episodios del mismo token separados ≥ 7 días. IS hasta 2026-05-31, OOS 2026-06-01 → 2026-10-31. Solo usa precios del día t y antes.
Uso: ~/.cache/opentrading_round4/venv/bin/python research/inv26_news/count_news.py → data/count.json"""
import json, os, sys, pathlib
import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "inv18_stbl"))
import run_inv18_stbl as K  # noqa: E402

OOS, END = K.OOS, K.END
D, C, Q = K.load_market()
R = np.log(C).diff()
rb = R["BTCUSDT"]
out = {"is": {}, "oos": 0, "tokens": {}, "is_total": 0}
for f in sorted((HERE / "data").glob("*.json")):
    a = f.stem
    if a in ("count",):
        continue
    j = json.loads(f.read_text())
    if "v2" not in j or j.get("missing_years"):
        out["tokens"][a] = "sin datos completos"
        continue
    sym = next((s for s in (f"{a}USDT", f"1000{a}USDT") if s in C.columns), None)
    if sym is None:
        out["tokens"][a] = "sin perp"
        continue
    d = pd.DataFrame(j["daily"], index=["n", "tot"]).T
    d.index = pd.to_datetime(d.index)
    d = d.astype(float)
    share = d["n"] / d["tot"].replace(0, np.nan)
    med = share.shift(1).rolling(60, min_periods=40).median()
    r = R[sym]
    beta = (r.rolling(60).cov(rb) / rb.rolling(60).var()).shift(1)
    h = (r - beta * rb).reindex(share.index)
    sd = h.shift(1).rolling(60, min_periods=40).std()
    ev = (share >= 3 * med) & (d["n"] >= 5) & (h.abs() < sd) & (med > 0)
    days, last = [], None
    for t in ev[ev].index:
        if last is None or (t - last).days >= 7:
            days.append(t); last = t
    days = pd.DatetimeIndex(days)
    out["tokens"][a] = int(len(days))
    for y, n in pd.Series(1, index=days[days < OOS]).groupby(days[days < OOS].year).sum().items():
        out["is"][str(y)] = out["is"].get(str(y), 0) + int(n)
    out["oos"] += int(((days >= OOS) & (days <= END)).sum())
out["is_total"] = sum(out["is"].values())
(HERE / "data" / "count.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out))
