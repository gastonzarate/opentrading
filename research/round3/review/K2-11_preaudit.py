"""Pre-auditoría de K2-11 (T5) por R. Eventos: lista de anuncios de T5 (sources.binance_perp_debuts, datos);
precios spot 1h de la caché. Cálculo propio, sin harness.battery/events ni t5.panel.

1. Universo: cuántos tokens anunciados quedan fuera porque fapi/spot REST no devuelve velas (delistados).
2. Reproducción: CAR log(token/BTC) en [t+1h, t+121h], t = apertura de la primera vela del perp.
3. Control clave: el pre-debut sube +21.6 % y el post es la reversión. ¿El post-debut cae más que el mismo token
   después de un pump comparable sin debut? Se compara contra ventanas del mismo token (±75 d) cuyo retorno
   anormal de las 48 h previas cae en el mismo quintil que el del evento, y se hace la regresión
   CAR_post ~ pre48 + dummy_debut sobre el panel de ventanas no solapadas.
4. Robustez: entrada a 1h / 2h / 4h, salida a 72h / 121h / 168h.
Un cluster de anuncio (mismo t) pesa una vez en la media y en el test.
"""
import os
import sys

import numpy as np
import pandas as pd
import statsmodels.api as sm

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from harness.data import binance  # noqa: E402  (datos)
from t5 import sources  # noqa: E402  (datos)

rng = np.random.default_rng(20261028)
H = pd.Timedelta("1h")


def lr_at(c, t):
    return np.log(c.reindex(c.index.union(t)).ffill().reindex(t).to_numpy())


def fine_control(E, P):
    """Mismo rango de pump previo: eventos vs ventanas sin debut con pre48 en el mismo tramo."""
    nd = P[P["debut"] == 0]
    out = []
    for lo, hi in ((0.05, 0.15), (0.15, 0.30), (0.30, 1.0), (0.10, 1.0)):
        e = E[(E["pre48"] >= lo) & (E["pre48"] < hi)]
        n_ = nd[(nd["pre48"] >= lo) & (nd["pre48"] < hi)]
        if len(e) and len(n_):
            out.append({"tramo": f"[{lo:.0%},{hi:.0%})", "n_debut": len(e), "car_debut_%": round(e["car_1_121"].mean() * 100, 2),
                        "n_sin_debut": len(n_), "car_sin_debut_%": round(n_["car"].mean() * 100, 2)})
    return out


def matched_bins(E, P, edges=(0.10, 0.15, 0.20, 0.30, 0.50, 10.0), n_rep=10000):
    """Eventos con pre48 >= 10 %: cada evento se compara con ventanas sin debut del mismo tramo de pre48.
    Estadístico = media por cluster; null = mismas posiciones con CAR sorteado del tramo."""
    nd = P[P["debut"] == 0]
    e = E[E["pre48"] >= edges[0]].copy()
    e["b"] = np.searchsorted(edges, e["pre48"], side="right") - 1
    nd = nd[nd["pre48"] >= edges[0]].assign(b=lambda x: np.searchsorted(edges, x["pre48"], side="right") - 1)
    pools = {b: nd.loc[nd["b"] == b, "car"].to_numpy() for b in range(len(edges) - 1)}
    e = e[e["b"].map(lambda b: len(pools.get(b, [])) > 0)]
    obs = e.groupby("t")["car_1_121"].mean().mean()
    r = np.random.default_rng(20261028)
    reps = np.array([e.assign(s=[pools[b][r.integers(len(pools[b]))] for b in e["b"]]).groupby("t")["s"].mean().mean()
                     for _ in range(n_rep)])
    return {"n_eventos": len(e), "clusters": e["t"].nunique(), "obs_%": round(obs * 100, 2), "placebo_%": round(reps.mean() * 100, 2),
            "p_bilateral": round((1 + (np.abs(reps - reps.mean()) >= abs(obs - reps.mean())).sum()) / (n_rep + 1), 4),
            "n_por_tramo_sin_debut": {int(b): len(v) for b, v in pools.items()}}


if __name__ == "__main__":
    d = sources.binance_perp_debuts()
    gap = (d["t"] - d["t_ann"]).dt.total_seconds() / 3600
    print("anuncios parseados:", len(d), "| sin primera vela perp (NaT):", int(d["t"].isna().sum()),
          "| sin spot (NaT):", int(d["spot_first"].isna().sum()))
    ev = d[d["t"].notna() & d["spot_first"].notna() & (gap >= 0) & (gap <= 72) & (d["spot_first"] < d["t"] - pd.Timedelta("14D"))]
    ev = ev.drop_duplicates("token").reset_index(drop=True)
    btc = binance.klines("BTCUSDT", "1h", "spot")["close"]
    rows, pan = [], []
    for r in ev.itertuples():
        try:
            c = binance.klines(r.spot_symbol, "1h", "spot", start=(r.t - pd.Timedelta("75D")).tz_convert(None),
                               end=min(r.t + pd.Timedelta("75D"), pd.Timestamp.now(tz="UTC")).tz_convert(None))["close"]
        except Exception:  # noqa: BLE001
            continue
        rel = (np.log(c) - np.log(btc.reindex(c.index))).dropna()
        if len(rel) < 24 * 60:
            continue
        def at(x):
            return rel.reindex(rel.index.union(x)).ffill().reindex(x).to_numpy()
        t0 = pd.DatetimeIndex([r.t])
        rec = {"token": r.token, "t": r.t, "pre48": float(at(t0)[0] - at(t0 - 48 * H)[0])}
        for a in (1, 2, 4):
            for b in (72, 121, 168):
                rec[f"car_{a}_{b}"] = float(at(t0 + b * H)[0] - at(t0 + a * H)[0])
        rows.append(rec)
        # panel de ventanas del mismo token (una cada 121 h, fuera de ±10 d del debut) para el control por pump
        grid = rel.index[(rel.index >= rel.index[0] + 48 * H) & (rel.index <= rel.index[-1] - 121 * H)][::121]
        grid = grid[np.abs((grid - r.t).total_seconds()) > 10 * 86400]
        pre = at(grid) - at(grid - 48 * H)
        post = at(grid + 121 * H) - at(grid + 1 * H)
        pan += [{"token": r.token, "pre48": p, "car": q, "debut": 0} for p, q in zip(pre, post) if np.isfinite(p) and np.isfinite(q)]
        pan.append({"token": r.token, "pre48": rec["pre48"], "car": rec["car_1_121"], "debut": 1})
    E = pd.DataFrame(rows)
    print("eventos con precios:", len(E), "| clusters (t únicos):", E["t"].nunique())
    cl = E.groupby("t")
    for col in [c for c in E.columns if c.startswith("car_")]:
        m = cl[col].mean()
        print(f"  {col}: media por cluster {m.mean()*100:+.2f} %  t={m.mean()/m.std(ddof=1)*np.sqrt(len(m)):+.2f}  hit<0 {np.mean(m<0):.2f}")
    print("  pre48 media", round(cl["pre48"].mean().mean() * 100, 2), "%")
    P = pd.DataFrame(pan).dropna()
    X = sm.add_constant(P[["pre48", "debut"]])
    fit = sm.OLS(P["car"], X).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(P["token"])[0]})
    print("regresión CAR_post ~ pre48 + debut (errores por token):")
    print("  ", {k: (round(fit.params[k], 4), round(fit.tvalues[k], 2)) for k in fit.params.index}, "n=", len(P))
    # placebo emparejado por quintil de pump previo dentro de los no-debut de todo el panel
    nd = P[P["debut"] == 0]
    qs = np.quantile(nd["pre48"], [0.2, 0.4, 0.6, 0.8])
    nd = nd.assign(q=np.searchsorted(qs, nd["pre48"]))
    E["q"] = np.searchsorted(qs, E["pre48"])
    pools = {q: nd.loc[nd["q"] == q, "car"].to_numpy() for q in range(5)}
    obs = cl["car_1_121"].mean().mean()
    reps = []
    for _ in range(5000):
        x = E.assign(s=[pools[q][rng.integers(len(pools[q]))] for q in E["q"]]).groupby("t")["s"].mean().mean()
        reps.append(x)
    reps = np.array(reps)
    print("placebo emparejado por quintil de pre48: media %+.2f %%, obs %+.2f %%, p bilateral %.4f" % (
        reps.mean() * 100, obs * 100, (1 + (np.abs(reps - reps.mean()) >= abs(obs - reps.mean())).sum()) / 5001))
    print("  eventos por quintil de pre48:", E["q"].value_counts().sort_index().to_dict(), "| corte q4 =", round(qs[-1] * 100, 1), "%")
    for row in fine_control(E, P):
        print("  ", row)
    big = P[P["pre48"] >= 0.10]
    fit2 = sm.OLS(big["car"], sm.add_constant(big[["pre48", "debut"]])).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(big["token"])[0]})
    print("  regresión solo pre48 >= 10 %:", {k: (round(fit2.params[k], 4), round(fit2.tvalues[k], 2)) for k in fit2.params.index}, "n=", len(big))
    print("  placebo por tramos finos de pre48 (>=10 %):", matched_bins(E, P))
    Eo = E.sort_values("t").reset_index(drop=True)
    cut = Eo["t"].iloc[int(len(Eo) * 0.6)]
    for lab, part in (("IS", Eo[Eo["t"] < cut]), ("OOS", Eo[Eo["t"] >= cut])):
        cm = part.groupby("t")["car_1_121"].mean()
        print(f"  {lab} desde {str(part['t'].iloc[0])[:10]}: CAR crudo {cm.mean()*100:+.2f} % (n={len(part)});",
              "exceso vs emparejado:", matched_bins(part, P, n_rep=5000))

