"""Re-corrida independiente de K3-13 por R (no importa el harness).

1. Calendario propio: vintage dates de ALFRED de UNRATE (misma Employment Situation que PAYEMS) y
   CPILFESL (mismo release CPI que CPIAUCNS). Se comparan contra las fechas de T3.
2. Spike = log C(R+30m)/C(R) con velas 15m spot (índice = fin de vela, C(R) es previo al release).
   σ = desvío de retornos 30m de los 30 días previos a R (sin incluir el spike).
3. Entrada: (a) en el close que cierra el spike (como T3) y (b) en el close de la barra siguiente
   (R+45m), que es la ejecución honesta pedida por el TL. Salida 4 h después de la entrada.
4. Mismo procedimiento en días hábiles SIN NFP ni CPI a las 08:30 ET (versión genérica).
   Diferencia release vs genérico con permutación de etiquetas sobre los días con spike.
"""
import glob
import os
import re

import numpy as np
import pandas as pd
import requests
from scipy import stats

D = os.path.expanduser("~/.cache/opentrading-research/data")
rng = np.random.default_rng(20261028)
COST = 0.0008


def vintages(sid):
    cache = f"/tmp/r_alfred_{sid}.txt"
    if not os.path.exists(cache):
        r = requests.get("https://alfred.stlouisfed.org/series/downloaddata", params={"seid": sid}, timeout=60,
                         headers={"User-Agent": "opentrading-research-review"})
        r.raise_for_status()
        open(cache, "w").write(r.text)
    ds = sorted(set(re.findall(r"\b(20\d\d-\d\d-\d\d)\b", open(cache).read())))
    d = pd.to_datetime(pd.Series(ds))
    return pd.DatetimeIndex(d[(d.dt.year >= 2017) & (d.dt.dayofweek < 5)])


def at_830(days):
    return pd.DatetimeIndex((pd.Series(days) + pd.Timedelta("8h30m")).dt.tz_localize("America/New_York")
                            .dt.tz_convert("UTC"))


fs = sorted(glob.glob(f"{D}/binance/spot/klines/BTCUSDT/15m/*.parquet"))
k = pd.concat(pd.read_parquet(f) for f in fs).sort_index()
close = k["close"].astype(float)
close = close[~close.index.duplicated(keep="last")]
lc = np.log(close)
r30 = lc.diff(2)


def table(rel):
    rel = rel[(rel > close.index[0] + pd.Timedelta("31D")) & (rel < close.index[-1] - pd.Timedelta("6h"))]
    c0 = lc.reindex(rel).to_numpy()
    c30 = lc.reindex(rel + pd.Timedelta("30min")).to_numpy()
    sp = c30 - c0
    sd = np.array([r30.loc[t - pd.Timedelta("30D"):t - pd.Timedelta("15min")].std() for t in rel])
    out = pd.DataFrame({"spike": sp, "sd": sd}, index=rel)
    for lab, lag in (("same", "30min"), ("next", "45min")):
        e = rel + pd.Timedelta(lag)
        out[f"fwd_{lab}"] = lc.reindex(e + pd.Timedelta("4h")).to_numpy() - lc.reindex(e).to_numpy()
    out["big"] = np.abs(out["spike"]) > 1.5 * out["sd"]
    out["sig"] = np.where(out["big"], out["spike"], 0.0)
    return out.dropna()


def summary(t, lab, fwd="fwd_next"):
    b = t[t["big"]]
    tr = -np.sign(b["spike"]) * (np.exp(b[fwd]) - 1) - COST
    yrs = (t.index[-1] - t.index[0]).days / 365.25
    return {"grupo": lab, "n": len(t), "n_spikes": len(b),
            "IC_con_ceros": round(stats.spearmanr(t["sig"], t[fwd]).statistic, 3),
            "IC_solo_spikes": round(stats.spearmanr(b["spike"], b[fwd]).statistic, 3) if len(b) > 5 else None,
            "trade_medio_%": round(tr.mean() * 100, 3), "win": round((tr > 0).mean(), 3),
            "t_trades": round(tr.mean() / tr.std(ddof=1) * np.sqrt(len(tr)), 2),
            "sharpe_anual": round(tr.mean() / tr.std(ddof=1) * np.sqrt(len(tr) / yrs), 2)}, tr


if __name__ == "__main__":
    nfp_r, cpi_r = vintages("UNRATE"), vintages("CPILFESL")
    # Limpieza: CPILFESL (SA) trae en febrero la revisión anual de factores estacionales (no es un
    # release de CPI): un release por mes, el último. UNRATE trae correcciones sueltas: uno por mes,
    # preferir viernes (el Employment Situation sale en viernes salvo feriados).
    def one_per_month(d, prefer_friday):
        g = pd.DataFrame({"d": d})
        g["m"] = g["d"].dt.to_period("M")
        if prefer_friday:
            g["k"] = g["d"].dt.dayofweek != 4
            g = g.sort_values(["m", "k", "d"]).groupby("m").head(1)
        else:
            g = g.sort_values(["m", "d"]).groupby("m").tail(1)
        return pd.DatetimeIndex(g["d"].sort_values())
    nfp_r, cpi_r = one_per_month(nfp_r, True), one_per_month(cpi_r, False)
    from_t3 = {}
    try:
        import sys
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
        from harness.data import macro_cal
        from_t3 = {"nfp": macro_cal.release_times("nfp"), "cpi": macro_cal.release_times("cpi")}
    except Exception as e:  # noqa: BLE001
        print("sin calendario de T3 para comparar:", e)
    mine = {"nfp": at_830(nfp_r), "cpi": at_830(cpi_r)}
    for kind in ("nfp", "cpi"):
        if kind in from_t3:
            a, b = set(mine[kind]), set(from_t3[kind])
            print(kind, "mío", len(a), "T3", len(b), "solo mío", sorted(str(x)[:10] for x in a - b)[:12],
                  "solo T3", sorted(str(x)[:10] for x in b - a)[:12])
    rel = mine["nfp"].union(mine["cpi"])
    ev = table(rel)
    rel_days = set(rel.normalize())
    wd = pd.bdate_range("2017-09-25", close.index[-1].tz_convert(None).normalize() - pd.Timedelta("1D"))
    gen_days = wd[~wd.isin(pd.DatetimeIndex([d.tz_convert("America/New_York").tz_localize(None).normalize()
                                             for d in rel]))]
    gen = table(at_830(gen_days))
    print("releases", len(rel), "usados", len(ev), "| días genéricos", len(gen))
    for fwd in ("fwd_same", "fwd_next"):
        print("--- entrada:", "mismo close (T3)" if fwd == "fwd_same" else "barra siguiente (R+45m)")
        s1, tr1 = summary(ev, "release", fwd)
        s2, tr2 = summary(gen, "sin release", fwd)
        print(s1)
        print(s2)
        obs = tr1.mean() - tr2.mean()
        pool = np.concatenate([tr1.to_numpy(), tr2.to_numpy()])
        null = np.empty(20000)
        for i in range(20000):
            p = rng.permutation(pool)
            null[i] = p[:len(tr1)].mean() - p[len(tr1):].mean()
        # diferencia de IC (solo spikes) con permutación de etiquetas
        b1, b2 = ev[ev["big"]], gen[gen["big"]]
        allb = pd.concat([b1.assign(g=1), b2.assign(g=0)])
        ic_d = stats.spearmanr(b1["spike"], b1[fwd]).statistic - stats.spearmanr(b2["spike"], b2[fwd]).statistic
        nd = np.empty(5000)
        for i in range(5000):
            g = rng.permutation(allb["g"].to_numpy())
            x, y = allb[g == 1], allb[g == 0]
            nd[i] = stats.spearmanr(x["spike"], x[fwd]).statistic - stats.spearmanr(y["spike"], y[fwd]).statistic
        print("  diff trade medio release−genérico: %+.3f%% p=%.4f | diff IC spikes: %+.3f p=%.4f" % (
            obs * 100, (1 + (np.abs(null) >= abs(obs)).sum()) / 20001, ic_d, (1 + (np.abs(nd) >= abs(ic_d)).sum()) / 5001))
    # OOS de la versión release con entrada honesta
    k60 = int(len(ev) * 0.6)
    for name, part in (("IS", ev.iloc[:k60]), ("OOS", ev.iloc[k60:])):
        s, tr = summary(part, f"release {name} desde {str(part.index[0])[:10]}")
        ic = stats.spearmanr(part["sig"], part["fwd_next"]).statistic
        nullic = np.array([stats.spearmanr(rng.permutation(part["sig"].to_numpy()), part["fwd_next"]).statistic
                           for _ in range(5000)])
        print(s, "p_IC_perm=%.4f" % ((1 + (np.abs(nullic) >= abs(ic)).sum()) / 5001))
    for kind in ("nfp", "cpi"):
        s, _ = summary(table(mine[kind]), kind)
        print(s)
