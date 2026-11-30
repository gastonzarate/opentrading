"""Conteo de episodios de la familia Investigación #24 antes de pre-registrar (no mira retornos).
Episodio = (token, día) con z ≥ 2 del Δ7d de log(tasa diaria media) frente a los 90 días previos, separado ≥ 7 días del anterior del mismo token,
con perp USDT-M vivo ese día (allperps_daily.pkl). IS 2021-01-01 → 2026-05-31; OOS desde 2026-06-01 (solo se cuenta, no se mira).
Uso: uv run --with pandas --with numpy python research/inv24_marginrate/count_marginrate.py → data/count.json y data/DONE_COUNT."""
import json, os, pathlib, collections
import numpy as np, pandas as pd

HERE = pathlib.Path(__file__).parent
R = HERE / "data" / "rates"


def daily(a):
    rows = json.loads((R / f"{a}.json").read_text())
    if len(rows) < 50:
        return None
    s = pd.Series({pd.to_datetime(t, unit="ms", utc=True): v for t, v in rows}).sort_index()
    # la tasa vigente se mantiene hasta el próximo cambio: muestreo horario hacia adelante y media diaria
    h = s.resample("1h").last().ffill()
    return h.resample("1D").mean().tz_localize(None)


def main():
    p = pd.read_pickle(os.path.expanduser("~/.cache/opentrading_round5/allperps_daily.pkl"))["close"]
    alive = {}
    for c in p.columns:
        b = c[:-4]
        for pre in ("1000000", "10000", "1000"):
            if b.startswith(pre) and len(b) > len(pre):
                b = b[len(pre):]
                break
        alive.setdefault(b, p[c].notna())
    out = {"tokens": 0, "is": collections.Counter(), "oos": 0, "by_token": {}, "weeks_ge8": 0}
    zs = {}
    for f in sorted(R.glob("*.json")):
        a = f.stem
        d = daily(a)
        if d is None or a not in alive:
            continue
        x = np.log(d.clip(lower=1e-7))
        dx = x - x.shift(7)
        z = (dx - dx.rolling(90).mean().shift(7)) / dx.rolling(90).std().shift(7)
        al = alive[a].reindex(z.index).fillna(False)
        z = z[al]
        zs[a] = z
        last, n = None, 0
        for t in z.index[z >= 2]:
            if last is None or (t - last).days >= 7:
                n += 1
                if t < pd.Timestamp("2026-06-01"):
                    out["is"][t.year] += 1
                else:
                    out["oos"] += 1
            last = t
        out["by_token"][a] = n
        out["tokens"] += 1
    Z = pd.DataFrame(zs)
    wk = Z.resample("W-MON").last().loc[:"2026-05-31"]
    out["weeks_ge8"] = int((wk.notna().sum(axis=1) >= 8).sum())
    out["is_total"] = int(sum(out["is"].values()))
    out["is"] = dict(sorted(out["is"].items()))
    (HERE / "data" / "count.json").write_text(json.dumps(out, indent=1, default=int))
    (HERE / "data" / "DONE_COUNT").write_text("ok")
    print(json.dumps({k: v for k, v in out.items() if k != "by_token"}, default=int))


if __name__ == "__main__":
    main()
