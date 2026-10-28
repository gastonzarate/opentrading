"""K3-05, variante DVOL: ¿caída real de IV o artefacto del roll de la interpolación 30d? (R, sin harness)

DVOL (Deribit) es IV 30d interpolada entre los vencimientos que rodean los 30 días. Si la caída de
24 h tras el expiry mensual es un artefacto del cambio de vencimientos, debería:
  (1) concentrarse en la barra del expiry (salto 08:00→09:00 UTC), no repartirse en las 24 h;
  (2) no aparecer, o aparecer distinta, en los viernes de expiry semanal;
  (3) revertir después (un artefacto de composición no cambia el precio de la vol a 30d real).
Se comparan: expiry mensual (último viernes), trimestral (último viernes de mar/jun/sep/dic),
semanal (resto de los viernes) y jueves 08:00 como control sin expiry relevante.
Índice DVOL = fin de barra: D(08:00) es el close de la barra 07-08, previo al expiry.
"""
import glob
import os

import numpy as np
import pandas as pd

D = os.path.expanduser("~/.cache/opentrading-research/data")
rng = np.random.default_rng(20261028)
fs = sorted(f for f in glob.glob(f"{D}/deribit/dvol/BTC/3600/*.parquet"))
dv = pd.concat(pd.read_parquet(f) for f in fs).sort_index()
dv = dv[~dv.index.duplicated(keep="last")]
ld = np.log(dv["close"].astype(float))

days = pd.date_range(ld.index[0].normalize() + pd.Timedelta(days=7), ld.index[-1].normalize() - pd.Timedelta(days=3),
                     freq="D")
fri = days[days.weekday == 4]
last_fri = fri[(fri + pd.Timedelta(days=7)).month != fri.month]
quarterly = last_fri[last_fri.month % 3 == 0]
monthly_nq = last_fri[last_fri.month % 3 != 0]
weekly = fri.difference(last_fri)
thu = days[days.weekday == 3]


def path(anchors_day, label):
    a = pd.DatetimeIndex(anchors_day) + pd.Timedelta(hours=8)

    def chg(h0, h1):
        return ld.reindex(a + pd.Timedelta(hours=h1)).to_numpy() - ld.reindex(a + pd.Timedelta(hours=h0)).to_numpy()

    out = {"grupo": label, "n": len(a)}
    for name, (h0, h1) in {"pre[-24,0]": (-24, 0), "salto[0,1]": (0, 1), "resto[1,24]": (1, 24),
                           "total[0,24]": (0, 24), "post[24,72]": (24, 72)}.items():
        x = chg(h0, h1)
        x = x[np.isfinite(x)]
        out[name] = f"{x.mean() * 100:+.2f}% (t={x.mean() / x.std(ddof=1) * np.sqrt(len(x)):+.1f})"
    return out, chg(0, 24), chg(0, 1)


def diff_test(x, y, n=20000):
    x, y = x[np.isfinite(x)], y[np.isfinite(y)]
    obs = x.mean() - y.mean()
    pool = np.concatenate([x, y])
    null = np.empty(n)
    for i in range(n):
        p = rng.permutation(pool)
        null[i] = p[:len(x)].mean() - p[len(x):].mean()
    return round(obs * 100, 2), round((1 + (np.abs(null) >= abs(obs)).sum()) / (n + 1), 4)


if __name__ == "__main__":
    res = {}
    for g, lab in ((quarterly, "trimestral"), (monthly_nq, "mensual no trimestral"), (weekly, "semanal"), (thu, "jueves (control)")):
        o, tot, jump = path(g, lab)
        res[lab] = (tot, jump)
        print(o)
    lm = np.concatenate([res["trimestral"][0], res["mensual no trimestral"][0]])
    print("total[0,24] mensual+trim vs semanal: diff %, p =", diff_test(lm, res["semanal"][0]))
    jm = np.concatenate([res["trimestral"][1], res["mensual no trimestral"][1]])
    print("salto[0,1] mensual+trim vs semanal: diff %, p =", diff_test(jm, res["semanal"][1]))
    print("semanal vs jueves total[0,24]:", diff_test(res["semanal"][0], res["jueves (control)"][0]))
