"""K3-10 — Cierres de CME (calendario real 'CME Globex Crypto' de pandas_market_calendars): reconciliación a la reapertura.

v2 (tras revisión del TL): el calendario ya no es el federal US. Se usa pandas_market_calendars 5.5.0, calendario
'CME Globex Crypto' (fuente pública; cmegroup.com bloquea scraping): 21 cierres completos 2017-2026 (Navidad, Año Nuevo;
Good Friday cerrado solo en 2018-20 y 2022, con cierre temprano 10:15 CT en 2021 y 2023-26; Columbus/Veterans abiertos) y 47 cierres tempranos (MLK, Presidents, Memorial, 4 de julio, Labor
Day, Thanksgiving...). Cada hueco entre el cierre de una sesión y la apertura de la siguiente que no sea el fin de semana
normal (viernes -> domingo) es un evento 'holiday gap'.

Diseño fijado ANTES de mirar resultados v2:
- Señal = retorno BTC acumulado durante el hueco (cierre de CME -> reapertura Globex), conocido en la reapertura.
  Se predicen las 1H/2H/4H siguientes. Mecanismo: reconciliación parcial = reversión -> expected_sign = −1. on_update.
- Primaria: todos los huecos de feriado (cierres completos + tempranos). Variantes: (2) solo cierres completos (21),
  (3) horizonte 4H.
- Placebo: la misma construcción en fines de semana normales (viernes cierre -> domingo apertura, según el mismo
  calendario): distribución del IC con 1000 submuestras del mismo n.
"""
import _t3 as t
import numpy as np
import pandas as pd
import pandas_market_calendars as pmc
from harness import stats
from harness.align import asof, forward_return

ID, TITLE = "K3-10", "CME Holiday Closure Vol-Bunching / Reopen Reconciliation"
c1h, fr = t.btc("1h"), t.funding()
sch = pmc.get_calendar("CME Globex Crypto").schedule("2017-12-18", "2026-10-26")
op, cl = sch["market_open"], sch["market_close"]
gap = (op.shift(-1) - cl)
nxt_open = op.shift(-1)
rows = pd.DataFrame({"close": cl, "reopen": nxt_open, "gap": gap}).dropna()
cd, od = rows["close"].dt.tz_convert("America/Chicago").dt.dayofweek, rows["reopen"].dt.tz_convert("America/Chicago").dt.dayofweek
weekend = (cd == 4) & (od == 6)
holiday = (rows["gap"] > pd.Timedelta("2h")) & ~weekend
full = holiday & (rows["gap"] >= pd.Timedelta("23h"))


def sig_of(mask):
    r = rows[mask]
    a, b = asof(c1h, r["close"].dt.as_unit("ns")), asof(c1h, r["reopen"].dt.as_unit("ns"))
    return pd.Series(np.log(b.to_numpy() / a.to_numpy()), index=r["reopen"].dt.as_unit("ns")).dropna()


sig_h, sig_full, sig_w = sig_of(holiday), sig_of(full), sig_of(weekend)
kw = dict(close=c1h, horizons=["1H", "2H", "4H"], primary="2H", expected_sign=-1, decision="on_update", n_perm=5000, funding=fr)
rule = lambda s: np.where(s > 0, -1.0, 1.0)  # noqa: E731
variants = [
    {"name": "holiday_gaps_2H", "primary": True, "description": "ret durante el hueco de feriado CME -> fwd 2H (reversión)", "result": t.battery.continuous(sig_h, rule=rule, hold="2H", **kw)},
    {"name": "full_closures_2H", "description": "solo cierres completos", "result": t.battery.continuous(sig_full, **kw)},
    {"name": "holiday_gaps_4H", "description": "idem horizonte primario 4H", "result": t.battery.continuous(sig_h, **{**kw, "primary": "4H"})},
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
    data_sources=[{"name": "pandas_market_calendars 'CME Globex Crypto' (calendario público de la bolsa)", "url": "https://pandas-market-calendars.readthedocs.io/en/latest/calendars.html", "range": "2017-12..2026-10"},
                  {"name": "CME holiday calendar (oficial) — intentado", "url": "https://www.cmegroup.com/tools-information/holiday-calendar.html", "range": "timeout/403"},
                  t.src(t.SRC_BINANCE, c1h), t.src(t.SRC_FUND, fr)],
    notes=(f"{len(sig_h)} huecos de feriado ({len(sig_full)} cierres completos; Good Friday cerrado solo en 2018-20 y 2022 (cierre temprano 10:15 CT en 2021 y 2023-26; esos 5 huecos viernes->domingo caen en el filtro de fin de semana y quedan fuera); Columbus/Veterans abiertos; CME cripto 24/7 desde 2026-05-29). Placebo fines de semana normales "
           f"(n={len(sig_w)}): IC feriado={ic_real:.3f}, null={null.mean():.3f}±{null.std():.3f}, p={p_plc:.3f}. Power limitado. v1 usaba feriados federales US (reemplazado)."))
print(ID, doc["verdict"], doc["verdict_reasons"])
for v in variants:
    print("  ", v["name"], t.verdict.summarize(v["result"]))
