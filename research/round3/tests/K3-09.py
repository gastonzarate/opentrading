"""K3-09 — Deriva/reversión alrededor del fixing BRR de CME (16:00 London).

Diseño fijado ANTES de mirar resultados:
- Anclas: 16:00 Europe/London de cada día hábil (fin de la ventana BRR 15:00–16:00 London), 2018→hoy, en UTC.
- Señal: retorno BTC de los 30 min previos [F−30m, F] (conocido en F). Mecanismo: deriva previa que revierte
  -> expected_sign = −1 sobre el retorno posterior. Horizontes 1H, 2H, 4H; primario 2H (la 1H es sub-horaria,
  parcialmente research-only; 2-4H operable). decision=on_update (1 obs por día).
- Placebo de HORA (lección 00:00 UTC): el mismo IC en 23 horas falsas (F+1h..F+23h) de los mismos días; p = rango de
  |IC real| entre las 24. También placebo de fin de semana (event study con candidatos solo sábados/domingos).
- Variantes: (1) IC pre30→fwd2H [primaria]; (2) event CAR [F−30m,F] (+1) contra placebo de fin de semana; (3) event CAR
  [F,F+1h] (−1) contra placebo de fin de semana.
"""
import _t3 as t
import numpy as np
import pandas as pd
from harness import stats
from harness.align import forward_return

ID, TITLE = "K3-09", "CME Settlement-Window (BRR 16:00 London) Drift"
c15, fr = t.btc("15m"), t.funding()
days = pd.bdate_range("2018-01-02", c15.index[-1].tz_localize(None).normalize() - pd.Timedelta("2D"))
F = pd.DatetimeIndex([pd.Timestamp(d) + pd.Timedelta("16h") for d in days]).tz_localize("Europe/London", ambiguous="NaT", nonexistent="NaT")
F = pd.DatetimeIndex(F[~pd.isna(F)]).tz_convert("UTC").as_unit("ns")
F = F[(F > c15.index[0] + pd.Timedelta("1D")) & (F < c15.index[-1] - pd.Timedelta("6h"))]


def pre30(times):
    a, b = t.asof(c15, times - pd.Timedelta("30min")), t.asof(c15, times)
    return pd.Series(np.log(b.to_numpy() / a.to_numpy()), index=times).dropna()


sig = pre30(F)
kw = dict(close=c15, horizons=["1H", "2H", "4H"], primary="2H", expected_sign=-1, decision="on_update", n_perm=5000, funding=fr)
rule = lambda s: np.where(s > 0, -1.0, 1.0)  # noqa: E731
we = lambda ix: ix  # noqa: E731
variants = [
    {"name": "pre30_to_fwd2h", "primary": True, "description": "reversión del ret 30m pre-fixing a 2H", "result": t.battery.continuous(sig, rule=rule, hold="2H", **kw)},
    {"name": "car_pre30m", "description": "CAR [F−30m,F] vs placebo fin de semana (+1)", "result": t.battery.event(c15, F, "-30min", "0min", expected_sign=1, n_placebo=3000, funding=fr)},
    {"name": "car_post1h", "description": "CAR [F,F+1h] vs placebo fin de semana (−1)", "result": t.battery.event(c15, F, "0min", "60min", expected_sign=-1, n_placebo=3000, funding=fr)},
]
# placebo de hora: 23 horas falsas
def ic_at(shift_h):
    T = F + pd.Timedelta(hours=shift_h)
    s = pre30(T)
    f = pd.Series(forward_return(c15, s.index, "2H").to_numpy(), index=s.index)
    ok = f.notna()
    return stats.spearman(s[ok], f[ok])


ic0 = ic_at(0)
plc = {h: ic_at(h) for h in range(1, 24)}
p_hour = float((1 + sum(abs(v) >= abs(ic0) for v in plc.values())) / (1 + len(plc)))
variants[0]["result"]["placebo_hour"] = {"ic_real": ic0, "p_rank_of_24": p_hour, "ic_by_shift_h": plc}
auto, _, _ = t.verdict.auto_verdict(variants[0]["result"], len(variants))
override = reason = None
if auto in (t.verdict.EDGE, t.verdict.WEAK) and p_hour > 0.05:
    override, reason = t.verdict.REFUTED, f"el patrón aparece igual en horas falsas (rango p={p_hour:.3f})"
doc = t.verdict.write_result(ID, TITLE, variants=variants, tester=t.TESTER, override=override, override_reason=reason,
    data_sources=[{"name": "CF Benchmarks BRR (ventana 15:00-16:00 London)", "url": "https://www.cfbenchmarks.com/data/indices/BRR", "range": "horario público"},
                  t.src({"name": "Binance spot BTCUSDT 15m", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/BTCUSDT/15m/"}, c15), t.src(t.SRC_FUND, fr)],
    notes=f"{len(F)} fixings. Placebo de hora: |IC real|={abs(ic0):.4f}, rango p={p_hour:.3f} entre 24 horas. Horizonte 1H es research-only; primario 2H.")
print(ID, doc["verdict"], doc["verdict_reasons"])
for v in variants:
    print("  ", v["name"], t.verdict.summarize(v["result"]))
