"""K3-10 — Cierres de CME por feriados US: reconciliación a la reapertura.

Diseño fijado ANTES de mirar resultados:
- Calendario de cierres: feriados federales US (pandas USFederalHolidayCalendar) + Good Friday. CME publica su calendario
  pero cmegroup.com bloquea scraping (403/timeouts); se usa este proxy (los cierres reales de crypto futures coinciden en
  Navidad, Año Nuevo, Thanksgiving parcial, etc.; no todos los federales cierran). Declarado como limitación.
- Cierre: desde el último settlement previo (22:00 UTC del día hábil anterior) hasta la reapertura Globex (23:00 UTC
  del feriado). Señal = retorno BTC acumulado durante el cierre (conocido en la reapertura). Se predice el retorno de las
  1H/2H/4H siguientes. Mecanismo: reconciliación parcial = reversión -> expected_sign = −1. on_update. n≈90.
- Placebo: el mismo procedimiento en fines de semana normales (viernes 22:00 UTC -> domingo 23:00 UTC reapertura):
  distribución del IC con 2000 submuestras del mismo n; p = posición del IC feriado.
- Variantes: (1) IC feriados, horizonte 2H [primaria]; (2) 4H; (3) solo feriados lunes.
"""
import _t3 as t
import numpy as np
import pandas as pd
from dateutil.easter import easter
from harness import stats
from harness.align import asof, forward_return
from pandas.tseries.holiday import USFederalHolidayCalendar

ID, TITLE = "K3-10", "CME Holiday Closure Vol-Bunching / Reopen Reconciliation"
c1h, fr = t.btc("1h"), t.funding()
hol = pd.DatetimeIndex(USFederalHolidayCalendar().holidays("2017-09-01", "2026-10-01"))
gf = pd.DatetimeIndex([pd.Timestamp(easter(y)) - pd.Timedelta("2D") for y in range(2017, 2027)])
hol = hol.append(gf).sort_values().unique()
hol = hol[hol.dayofweek < 5]


def closure(reopen_day_utc23):
    ro = pd.DatetimeIndex(reopen_day_utc23).tz_localize("UTC").as_unit("ns")
    prev = []
    for d in ro:
        p = d.normalize() - pd.Timedelta("1D")
        while p.dayofweek >= 5 or p.tz_localize(None) in hol:
            p -= pd.Timedelta("1D")
        prev.append(p + pd.Timedelta("22h"))
    prev = pd.DatetimeIndex(prev)
    a, b = asof(c1h, prev), asof(c1h, ro)
    return pd.Series(np.log(b.to_numpy() / a.to_numpy()), index=ro).dropna()


sig_h = closure(hol + pd.Timedelta("23h"))
mon = hol[hol.dayofweek == 0]
sig_mon = closure(mon + pd.Timedelta("23h"))
# fines de semana normales: reapertura domingo 23:00 UTC, cierre desde viernes 22:00 UTC
sun = pd.date_range(c1h.index[0].normalize() + pd.Timedelta("8D"), c1h.index[-1] - pd.Timedelta("2D"), freq="W-SUN", tz="UTC")
sig_w = closure(sun.tz_localize(None) + pd.Timedelta("23h")) if False else None
ro = (sun + pd.Timedelta("23h")).as_unit("ns")
a, b = asof(c1h, ro - pd.Timedelta("49h")), asof(c1h, ro)
sig_w = pd.Series(np.log(b.to_numpy() / a.to_numpy()), index=ro).dropna()
kw = dict(close=c1h, horizons=["1H", "2H", "4H"], primary="2H", expected_sign=-1, decision="on_update", n_perm=5000, funding=fr)
rule = lambda s: np.where(s > 0, -1.0, 1.0)  # noqa: E731
variants = [
    {"name": "holiday_2H", "primary": True, "description": "ret durante cierre -> fwd 2H tras reapertura (reversión)", "result": t.battery.continuous(sig_h, rule=rule, hold="2H", **kw)},
    {"name": "holiday_4H", "description": "idem horizonte primario 4H", "result": t.battery.continuous(sig_h, **{**kw, "primary": "4H"})},
    {"name": "holiday_monday", "description": "solo feriados lunes", "result": t.battery.continuous(sig_mon, **kw)},
]


def ic_of(sig, h="2H"):
    f = pd.Series(forward_return(c1h, sig.index, h).to_numpy(), index=sig.index)
    ok = f.notna()
    return stats.spearman(sig[ok], f[ok])


ic_real = ic_of(sig_h)
rng = np.random.default_rng(3)
null = np.array([ic_of(sig_w.iloc[rng.choice(len(sig_w), size=len(sig_h), replace=False)]) for _ in range(1000)])
p_plc = float((1 + np.sum(np.abs(null - null.mean()) >= abs(ic_real - null.mean()))) / (1 + len(null)))
variants[0]["result"]["placebo_weekends"] = {"ic_holiday": ic_real, "null_mean": float(null.mean()), "null_sd": float(null.std()), "p_two_sided": p_plc}
auto, _, _ = t.verdict.auto_verdict(variants[0]["result"], len(variants))
override = reason = None
if auto in (t.verdict.EDGE, t.verdict.WEAK) and p_plc >= 0.05:
    override, reason = t.verdict.REFUTED, f"mismo patrón en fines de semana normales (placebo p={p_plc:.3f})"
doc = t.verdict.write_result(ID, TITLE, variants=variants, tester=t.TESTER, override=override, override_reason=reason,
    data_sources=[{"name": "Feriados federales US (pandas) como proxy del calendario CME", "url": "https://www.cmegroup.com/tools-information/holiday-calendar.html", "range": "cmegroup.com: timeout/403"},
                  t.src(t.SRC_BINANCE, c1h), t.src(t.SRC_FUND, fr)],
    notes=f"{len(sig_h)} cierres por feriado ({len(sig_mon)} lunes). Placebo fines de semana normales (n={len(sig_w)}): IC feriado={ic_real:.3f}, null={null.mean():.3f}±{null.std():.3f}, p={p_plc:.3f}. Calendario CME real no accesible (proxy federal+Good Friday). Power limitado.")
print(ID, doc["verdict"], doc["verdict_reasons"])
for v in variants:
    print("  ", v["name"], t.verdict.summarize(v["result"]))
