"""K3-13 — CPI/NFP: sobre-reacción inicial y reversión (v2, tras revisión del TL).

Diseño fijado ANTES de mirar resultados (v1) + endurecimientos pedidos por el TL (v2, declarados):
- Eventos: publicaciones CPI y NFP 08:30 ET (fechas reales de publicación desde ALFRED vintages; verificadas contra
  calendarios BLS 2023-24 conocidos, hora 08:30 ET con DST: la barra 15m [08:30,08:45] tiene |ret| medio 62.8 bp vs
  22.3 bp de base y no hay pico a ±1 h ni ±1 día -> fechado y hora alineados; se descartó una vintage espuria 2026-09-01).
- Spike = retorno log BTC 15m en [release, release+30m]; σ = desvío de los retornos 30m de los últimos 30 días.
  Señal = spike si |spike| > 1.5σ, si no 0. Mecanismo: reversión (expected_sign = −1). Horizontes 2H, 4H, 8H; primario 4H.
- EJECUCIÓN (v2): velas 15m. El spike se mide con la barra que cierra en release+30m; la entrada se hace en el cierre
  de la barra SIGUIENTE (release+45m), nunca en el cierre de la barra con la que se mide el spike. Primaria = entrada
  release+45m; la variante 'entry_30m' (v1) queda como comparación.
- Prueba central (TL): la misma regla a las 08:30 ET en días hábiles SIN dato. IC, n y Sharpe neto de ambos grupos,
  diferencia de IC y p por permutación de etiquetas dato/sin dato (10000 permutaciones). Si la diferencia no es
  significativa el veredicto es DÉBIL-REAL como máximo (reversión intradía genérica).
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
allr = pd.DatetimeIndex(nfp.append(cpi).sort_values().unique())
lo, hi = c15.index[0] + pd.Timedelta("40D"), c15.index[-1] - pd.Timedelta("9h")
allr = allr[(allr > lo) & (allr < hi)]
r30 = np.log(c15).diff(2)
sd30 = r30.rolling(30 * 96, min_periods=10 * 96).std()


def build(times, thr, entry="45min"):
    """Serie indexada por el instante de ENTRADA (release+entry). El spike usa solo hasta release+30m."""
    t0, t1 = asof(c15, times), asof(c15, times + pd.Timedelta("30min"))
    sp = pd.Series(np.log(t1.to_numpy() / t0.to_numpy()), index=times)
    sig = asof(sd30, times + pd.Timedelta("30min")).to_numpy()
    s = sp.where(np.abs(sp.to_numpy()) > thr * sig, 0.0) if thr else sp
    s.index = times + pd.Timedelta(entry)
    return s.dropna()


kw = dict(close=c15, horizons=["2H", "4H", "8H"], primary="4H", expected_sign=-1, decision="on_update", n_perm=5000, funding=fr)
rule = lambda s: np.where(s > 0, -1.0, np.where(s < 0, 1.0, 0.0))  # noqa: E731
variants = [
    {"name": "fade_entry45m", "primary": True, "description": "fade del spike 30m >1.5σ, entrada release+45m", "result": t.battery.continuous(build(allr, 1.5), rule=rule, hold="4H", **kw)},
    {"name": "fade_entry30m", "description": "v1: entrada release+30m (cierre de la barra del spike)", "result": t.battery.continuous(build(allr, 1.5, "30min"), rule=rule, hold="4H", **kw)},
    {"name": "raw_spike_all", "description": "spike crudo, todos, entrada 45m", "result": t.battery.continuous(build(allr, 0), **kw)},
    {"name": "nfp_only", "description": "solo NFP", "result": t.battery.continuous(build(nfp[nfp.isin(allr)], 1.5), **kw)},
    {"name": "cpi_only", "description": "solo CPI", "result": t.battery.continuous(build(cpi[cpi.isin(allr)], 1.5), **kw)},
]

# ---- grupo control: 08:30 ET de días hábiles sin CPI/NFP (misma hora ET, DST correcto)
ev_days = set(d.tz_convert("America/New_York").strftime("%Y-%m-%d") for d in allr)
days = pd.bdate_range(allr[0].tz_convert("America/New_York").tz_localize(None).normalize(), allr[-1].tz_convert("America/New_York").tz_localize(None).normalize())
days = [d for d in days if d.strftime("%Y-%m-%d") not in ev_days]
ctrl = pd.DatetimeIndex([d + pd.Timedelta("8h30m") for d in days]).tz_localize("America/New_York", ambiguous="NaT", nonexistent="NaT")
ctrl = pd.DatetimeIndex(ctrl[~pd.isna(ctrl)]).tz_convert("UTC").as_unit("ns")
ctrl = ctrl[(ctrl > lo) & (ctrl < hi)]


def xy(times):
    s = build(times, 1.5)
    f = pd.Series(forward_return(c15, s.index, "4H").to_numpy(), index=s.index)
    ok = f.notna()
    return s[ok], f[ok]


sa, fa = xy(allr)
sb, fb = xy(ctrl)
ic_a, ic_b = stats.spearman(sa, fa), stats.spearman(sb, fb)
pa = t.battery.continuous(sa, rule=rule, hold="4H", **kw)
pb = t.battery.continuous(sb, rule=rule, hold="4H", **kw)
# permutación de etiquetas dato / sin dato sobre el pool
pool_s, pool_f = pd.concat([sa, sb]), pd.concat([fa, fb])
na, N = len(sa), len(pool_s)
rng = np.random.default_rng(11)
obs = ic_a - ic_b
xs, ys = pool_s.to_numpy(), pool_f.to_numpy()
diffs = np.empty(10000)
for i in range(10000):
    ix = rng.permutation(N)
    a, b = ix[:na], ix[na:]
    diffs[i] = stats.spearman(xs[a], ys[a]) - stats.spearman(xs[b], ys[b])
p_diff = float((1 + np.sum(np.abs(diffs) >= abs(obs))) / 10001)
p_one = float((1 + np.sum(diffs <= obs)) / 10001)  # a favor: IC con dato más negativo
oos_p = variants[0]["result"]["horizons"]["4H"]["oos"]
cmp = {"con_dato": {"ic": ic_a, "n_total": len(sa), "n_activos": int((sa != 0).sum()),
                    "sharpe_neto": (pa.get("pnl") or {}).get("sharpe"), "pnl_total": (pa.get("pnl") or {}).get("total"), "n_trades": (pa.get("pnl") or {}).get("n_trades")},
       "sin_dato_08:30ET": {"ic": ic_b, "n_total": len(sb), "n_activos": int((sb != 0).sum()),
                            "sharpe_neto": (pb.get("pnl") or {}).get("sharpe"), "pnl_total": (pb.get("pnl") or {}).get("total"), "n_trades": (pb.get("pnl") or {}).get("n_trades")},
       "diff_ic": obs, "p_perm_etiquetas_bilateral": p_diff, "p_perm_etiquetas_unilateral": p_one, "n_perm": 10000,
       "oos_p_perm_solo_oos": oos_p.get("oos_p_perm"), "oos_ic": oos_p.get("oos_ic"), "is_ic": oos_p.get("is_ic")}
variants[0]["result"]["control_days_comparison"] = cmp
auto, _, _ = t.verdict.auto_verdict(variants[0]["result"], len(variants))
override = reason = None
if auto == t.verdict.EDGE:
    override, reason = t.verdict.WEAK, (
        "DÉBIL-REAL por decisión del TL tras la re-corrida independiente de R (review/K3-13_rerun.py, commit 7b8995f): "
        "(1) la especificidad al dato depende de la métrica: mi IC con ceros p=0.039 (unilateral 0.020), R con IC solo de spikes p=0.07 "
        "y con trade medio p=0.35 (release +0.46 %/trade vs genérico +0.16 %); un EDGE debe pasar las tres; "
        "(2) OOS solo: p=0.11 (IC −0.186, n≈86); "
        "(3) el efecto lo carga NFP (IC −0.264, p=0.009; CPI −0.145, p=0.12) y quedarse con NFP sería una elección a posteriori.")
doc = t.verdict.write_result(ID, TITLE, variants=variants, tester=t.TESTER, override=override, override_reason=reason,
    data_sources=[{"name": "ALFRED vintage dates NFP/CPI (fechas de publicación BLS)", "url": "https://alfred.stlouisfed.org/series/downloaddata?seid=PAYEMS", "range": "2017..2026"},
                  t.src({"name": "Binance spot BTCUSDT 15m", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/BTCUSDT/15m/"}, c15), t.src(t.SRC_FUND, fr)],
    notes=(f"{len(allr)} releases; velas 15m; entrada release+45m. Con dato: IC={ic_a:.3f} (n_act={cmp['con_dato']['n_activos']}, Sharpe={cmp['con_dato']['sharpe_neto']}); "
           f"sin dato 08:30 ET: IC={ic_b:.3f} (n={len(sb)}, n_act={cmp['sin_dato_08:30ET']['n_activos']}, Sharpe={cmp['sin_dato_08:30ET']['sharpe_neto']}); "
           f"diff IC={obs:.3f}, p perm etiquetas bilateral={p_diff:.3f} / unilateral={p_one:.3f}. OOS p (60/40)={oos_p.get('oos_p_perm')}. "
           "Fechas ALFRED verificadas (pico de |ret| a las 08:30 ET en ambos DST). Veredicto 🟡 con override: ver override_reason; contraste independiente de R en review/K3-13_rerun.py (7b8995f): releases +0.46 %/trade t=2.25 vs días genéricos 08:30 ET +0.16 %, dif p=0.35. Tabla de conciliación de R (review/K3-13_reconcile.py, 29b5a51), con dato vs sin dato: IC con ceros −0.194/−0.183 vs −0.033/−0.036, p 0.039 (T3)/0.059 (R); IC con ceros con densidad de spikes emparejada −0.183 vs −0.060, p 0.045; IC solo spikes −0.314 vs −0.065, p 0.07; trade medio +0.46 % vs +0.16 %, p 0.35. Diferencia de p = métrica (los días con dato tienen 3x más spikes >1.5σ: 37 % vs 12 %), sin error en ningún lado."))
print(ID, doc["verdict"], doc["verdict_reasons"])
print(cmp)
for v in variants:
    print("  ", v["name"], t.verdict.summarize(v["result"]))
