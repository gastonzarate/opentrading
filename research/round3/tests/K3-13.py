"""K3-13 — CPI/NFP: sobre-reacción inicial y reversión.

Diseño fijado ANTES de mirar resultados:
- Eventos: publicaciones CPI y NFP (08:30 ET; fechas reales de publicación desde ALFRED vintages).
- Spike = retorno log de BTC 15m en [release, release+30m]. Se opera DESPUÉS de conocerlo (decisión en release+30m).
  Señal primaria = spike si |spike| > 1.5σ (σ = desvío de los últimos 30 días de retornos 30m, conocido en t), si no 0.
- Mecanismo: reversión -> expected_sign = −1. Horizontes 2H, 4H, 8H; primario 4H. on_update (1 obs por release).
- Placebo clave: el MISMO procedimiento (spike 30m desde 13:30 UTC → fwd 4H) en días hábiles SIN release; 5000 sorteos
  del mismo n; se reporta p del IC de reversión contra ese placebo. Si la reversión es igual de fuerte sin release,
  es reversión intradía genérica -> REFUTADA (override documentado).
- Variantes: (1) |spike|>1.5σ [primaria]; (2) spike crudo todos los eventos; (3) solo NFP; (4) solo CPI.
"""
import _t3 as t
import numpy as np
import pandas as pd
from harness import stats
from harness.align import asof, forward_return
from harness.data import macro_cal

ID, TITLE = "K3-13", "CPI/NFP Vol-Crush Reversal"
c15, fr = t.btc("15m"), t.funding()
nfp, cpi = macro_cal.release_times("nfp"), macro_cal.release_times("cpi")
allr = nfp.append(cpi).sort_values().unique()
allr = pd.DatetimeIndex(allr)
allr = allr[(allr > c15.index[0] + pd.Timedelta("40D")) & (allr < c15.index[-1] - pd.Timedelta("9H"))]
r30 = np.log(c15).diff(2)
sd30 = r30.rolling(30 * 96, min_periods=10 * 96).std()


def spike_at(times):
    t0, t1 = asof(c15, times), asof(c15, times + pd.Timedelta("30min"))
    return pd.Series(np.log(t1.to_numpy() / t0.to_numpy()), index=times + pd.Timedelta("30min"))


def build(times, thr):
    sp = spike_at(times)
    sig = asof(sd30, sp.index).to_numpy()
    s = sp.where(np.abs(sp.to_numpy()) > thr * sig, 0.0) if thr else sp
    return s.dropna()


kw = dict(close=c15, horizons=["2H", "4H", "8H"], primary="4H", expected_sign=-1, decision="on_update", n_perm=5000, funding=fr)
rule = lambda s: np.where(s > 0, -1.0, np.where(s < 0, 1.0, 0.0))  # noqa: E731
prim = build(allr, 1.5)
variants = [
    {"name": "fade_gt1.5sigma", "primary": True, "description": "fade del spike 30m si |spike|>1.5σ", "result": t.battery.continuous(prim, rule=rule, hold="4H", **kw)},
    {"name": "raw_spike_all", "description": "spike crudo, todos", "result": t.battery.continuous(build(allr, 0), **kw)},
    {"name": "nfp_only", "description": "solo NFP, >1.5σ", "result": t.battery.continuous(build(nfp[nfp.isin(allr)], 1.5), **kw)},
    {"name": "cpi_only", "description": "solo CPI, >1.5σ", "result": t.battery.continuous(build(cpi[cpi.isin(allr)], 1.5), **kw)},
]
# placebo: mismas horas del día en días hábiles sin release
hour = allr.hour.to_numpy()
days = pd.date_range(c15.index[0].normalize() + pd.Timedelta("41D"), c15.index[-1] - pd.Timedelta("2D"), freq="1D", tz="UTC")
ev_days = set(allr.normalize())
rng = np.random.default_rng(7)
pool = [d for d in days if d.day_of_week < 5 and d not in ev_days]
frd = lambda times: forward_return(c15, times + pd.Timedelta("30min"), "4H").to_numpy()  # noqa: E731


def ic_for(times):
    """Mismo estadístico que la primaria: Spearman(spike filtrado >1.5σ [incl. ceros], fwd 4H) sobre TODOS los tiempos."""
    sp = build(times, 1.5)
    f = pd.Series(frd(sp.index - pd.Timedelta("30min")), index=sp.index)
    ok = f.notna()
    return stats.spearman(sp[ok], f[ok]), int(ok.sum())


ev_ic, n_ev = ic_for(allr)
pool = pd.DatetimeIndex(pool)
rel_times = lambda: pool[rng.choice(len(pool), size=len(allr), replace=False)] + pd.to_timedelta(hour, unit="h") + pd.to_timedelta(allr.minute.to_numpy(), unit="min")  # noqa: E731
NDRAW = 1000
null = np.array([ic_for(rel_times())[0] for _ in range(NDRAW)])
p_plc = float((1 + np.sum(np.abs(null - np.nanmean(null)) >= abs(ev_ic - np.nanmean(null)))) / (1 + NDRAW))
variants[0]["result"]["placebo_no_release_days"] = {"ic_events": ev_ic, "n_events_used": n_ev, "null_mean": float(np.nanmean(null)),
                                                    "null_sd": float(np.nanstd(null)), "p_two_sided": p_plc, "n_draws": NDRAW}
auto, _, _ = t.verdict.auto_verdict(variants[0]["result"], len(variants))
override = reason = None
if auto in (t.verdict.EDGE, t.verdict.WEAK) and p_plc >= 0.05:
    override, reason = t.verdict.REFUTED, f"la reversión es igual de fuerte en días sin release (placebo p={p_plc:.3f})"
doc = t.verdict.write_result(ID, TITLE, variants=variants, tester=t.TESTER, override=override, override_reason=reason,
    data_sources=[{"name": "ALFRED vintage dates NFP/CPI (fechas de publicación BLS)", "url": "https://alfred.stlouisfed.org/series/downloaddata?seid=PAYEMS", "range": "2017..2026"},
                  t.src({"name": "Binance spot BTCUSDT 15m", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/BTCUSDT/15m/"}, c15), t.src(t.SRC_FUND, fr)],
    notes=f"{len(allr)} releases ({len(nfp)} NFP + {len(cpi)} CPI). Placebo días sin release: IC eventos={ev_ic:.3f} vs null sd={np.nanstd(null):.3f}, p={p_plc:.3f} ({NDRAW} sorteos). Fechas BLS desde ALFRED (403 en bls.gov).")
print(ID, doc["verdict"], doc["verdict_reasons"])
for v in variants:
    print("  ", v["name"], t.verdict.summarize(v["result"]))
