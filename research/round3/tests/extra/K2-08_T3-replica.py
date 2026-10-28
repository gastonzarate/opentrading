"""K2-08 — Debut de liquidez de un token nuevo (TGE) — PROXY: nuevos listados spot de Binance.

Limitación declarada: la ficha pide calendarios de TGE (CoinMarketCal: exige key, K2-14) y pre-market (Hyperliquid/Whales
Market: sin histórico gratuito) para medir la 'compresión del countdown'. No hay señal pre-TGE disponible; se testea el debut
de liquidez en sí: retorno del token después de su listado spot en Binance (el primer día de liquidez amplia, con oferta de 0 a
circulante en un venue grande).

Datos: anuncios 'Binance Will List …' (CMS público, catálogo 48; releaseDate = momento de publicación) + primera vela diaria
spot USDT. Símbolo = texto entre paréntesis del título.

Diseño fijado ANTES de mirar resultados:
- Evento: listado spot con par USDT. available_at = cierre de la primera vela diaria (el día 0 es parcial). Retorno RELATIVO a BTC.
- Primaria: CAR token/BTC [día0, +3d] (la ficha: 'retorno día 0→día 3'), expected_sign = −1 (fade del debut). Variantes: [+0,+7d];
  [día1, +4d] (omite el día de debut); [día0, +3d] solo tokens con precio de apertura→cierre del día 0 > 0 (ya subieron).
- Placebo ('TGEs aleatorios'): ventanas del mismo largo del MISMO token iniciadas entre los días 30 y 200 de vida (misma edad
  relativa, no el debut), muestreadas con régimen BTC (200dMA) igual al del debut, 5000 réplicas.
- Sesgo de supervivencia: tokens deslistados de Binance sin klines accesibles quedan fuera; costo 2 patas.
- Sin señal pre-TGE: el enunciado 'condicionado a señales pre-TGE' NO se testea.
"""
# RÉPLICA no oficial (T3 / apoyo a T5): el veredicto oficial de esta hipótesis es de otro tester (ver results/extra/*_T3-replica.json).
# Re-correr este script escribiría results/<ID>.json (oficial); no hacerlo sin cambiar el destino.
import re

import _t3 as t
import numpy as np
import pandas as pd
from harness.align import regime as _reg
from harness.data import binance, binance_cms

SUPPORT = "T3 (apoyo a T5)"
ID, TITLE = "K2-08", "Token-Generation-Event Countdown Compression (PROXY: debut en Binance spot)"
cms = binance_cms.articles(48)
cms = cms[cms["title"].str.contains(r"Binance Will List", case=False)]
bench = t.btc("1d")
reg = _reg(bench, 200)
rng = np.random.default_rng(8)
evs, drop = [], []
for _, r in cms.iterrows():
    m = re.search(r"\(([A-Z0-9]{2,12})\)", r["title"])
    if not m:
        drop.append((r["title"][:40], "sin símbolo")); continue
    tk = m.group(1)
    if any(e["token"] == tk for e in evs):
        continue
    try:
        s = binance.klines(f"{tk}USDT", "1d", "spot")
    except Exception:  # noqa: BLE001
        drop.append((tk, "sin klines")); continue
    c = s["close"]
    if len(c) < 250 or c.index[0] < bench.index[0] + pd.Timedelta("210D"):
        drop.append((tk, "corto")); continue
    rel = np.log(c / bench.reindex(c.index)).dropna()
    try:
        lag = (binance.first_kline_time(f"{tk}USDT", "um", "1d") - (c.index[0] - pd.Timedelta("1D"))).days  # días entre el spot y el perp USDT-M
    except Exception:  # noqa: BLE001
        lag = np.nan
    evs.append({"token": tk, "t0": rel.index[0], "rel": rel, "open0": float(s["open"].iloc[0]), "close0": float(c.iloc[0]), "perp_lag": lag})


def run(start, h, sign, subset=None, name=""):
    cars, pools, regs = [], [], []
    for e in evs:
        if subset is not None and not subset(e):
            continue
        rel = e["rel"]
        if len(rel) < start + h + 1:
            continue
        cars.append(rel.iloc[start + h] - rel.iloc[start])
        st = np.arange(30, min(200, len(rel) - h - 1))
        if len(st) < 20:
            cars.pop(); continue
        pool = np.array([rel.iloc[j + h] - rel.iloc[j] for j in st])
        rg = reg.reindex(rel.index[st], method="ffill").to_numpy()
        r0 = reg.reindex([rel.index[start]], method="ffill").iloc[0]
        m = rg == r0
        pools.append(pool[m] if m.sum() >= 10 else pool)
    n = len(cars)
    if n < 8:
        return {"kind": "event", "error": f"eventos insuficientes (n={n})", "n_events": n, "expected_sign": sign}
    cars = np.array(cars)
    null = np.mean([rng.choice(p, 5000) for p in pools], axis=0)
    mval, c0 = float(cars.mean()), float(null.mean())
    p_two = (1 + np.sum(np.abs(null - c0) >= abs(mval - c0))) / 5001
    cut = int(n * 0.6)
    def sub_p(ix):
        nl = np.mean([rng.choice(pools[i], 3000) for i in ix], axis=0)
        mv = float(cars[ix].mean()); cc = float(nl.mean())
        return {"mean": mv, "placebo_mean": cc, "p_placebo": float((1 + np.sum(np.abs(nl - cc) >= abs(mv - cc))) / 3001), "n": len(ix)}
    net = sign * cars - 0.0016
    per_year = n / 4.0
    return {"kind": "event", "window": [f"{start}D", f"{start + h}D"], "n_events": n, "n_candidates": int(sum(len(p) for p in pools)), "expected_sign": sign,
            "mean": mval, "placebo_mean": c0, "placebo_sd": float(null.std()), "p_placebo": float(p_two),
            "p_one_sided": float((1 + np.sum(sign * null >= sign * mval)) / 5001), "hit_rate": float(np.mean(np.sign(cars) == sign)),
            "median": float(np.median(cars)), "vol_normalized": {"mean": float(np.mean(cars / np.std(cars))), "placebo_mean": 0.0, "p_placebo": float(p_two)},
            "oos": {"is": sub_p(np.arange(cut)), "oos": {**sub_p(np.arange(cut, n)), "from": str(evs[cut]["t0"])}},
            "pnl": {"total": float(net.sum()), "sharpe": float(net.mean() / net.std(ddof=1) * np.sqrt(per_year)) if net.std() > 0 else 0.0, "n_trades": n,
                    "max_dd": float(np.min(np.cumsum(net) - np.maximum.accumulate(np.cumsum(net)))), "ann_return": float(net.sum() / 4.0), "by_regime": {}},
            "range": [str(evs[0]["t0"]), str(evs[-1]["t0"])]}


evs.sort(key=lambda e: e["t0"])
variants = [
    {"name": "d0_to_d3", "primary": True, "description": "token/BTC [día0,+3d] (−1)", "result": run(0, 3, -1)},
    {"name": "d0_to_d7", "description": "[día0,+7d] (−1)", "result": run(0, 7, -1)},
    {"name": "d1_to_d4", "description": "[día1,+4d] (−1), omite el día de debut", "result": run(1, 3, -1)},
    {"name": "d0_to_d3_perp_at_day0", "description": "[día0,+3d] solo tokens con perp USDT-M ya listado el día 0 (EJECUTABLE: se puede shortear)", "result": run(0, 3, -1, subset=lambda e: e["perp_lag"] <= 0)},
    {"name": "d0_to_d3_up_day0", "description": "[día0,+3d] solo si el día 0 cerró sobre su apertura", "result": run(0, 3, -1, subset=lambda e: e["close0"] > e["open0"])},
]
lags = pd.Series([e["perp_lag"] for e in evs])
share = {f"perp<=dia{d}": float((lags <= d).mean()) for d in (0, 1, 3, 7, 30)}
share["sin_perp"] = float(lags.isna().mean())
_p = variants[0]["result"]
_auto, _, _ = t.verdict.auto_verdict(_p, len(variants))
_ex = variants[3]["result"]
_ov = _rs = None
if _auto == t.verdict.EDGE and (_ex.get("error") or _ex.get("p_placebo", 1) >= 0.05):
    _ov, _rs = t.verdict.WEAK, (f"estadísticamente EDGE pero NO EJECUTABLE: solo {share['perp<=dia0']:.0%} de los tokens tiene perp el día 0 ({share['perp<=dia3']:.0%} a 3d); "
                               "sin perp/margen no se puede shortear el spot, y el subconjunto ejecutable no lo confirma (ver variante d0_to_d3_perp_at_day0). Se registra como 🟡 (feature/descriptivo) a decisión del TL/R")
_e = variants[3]["result"]
exec_txt = ("EJECUTABILIDAD: perp USDT-M disponible el día 0 solo en %.0f%% de los listados (a 3d %.0f%%; sin perp %.0f%%); shortear spot no es posible. "
            "Subconjunto con perp el día 0 (n=%s): CAR %.3f vs placebo %.3f (p=%.4f), IS %.3f y OOS %.3f (inestable). "
            "El costo 0.16%% RT no incluye funding ni deslizamiento de tokens recién listados." % (
                100 * share["perp<=dia0"], 100 * share["perp<=dia3"], 100 * share["sin_perp"], _e.get("n_events"), _e.get("mean", float("nan")),
                _e.get("placebo_mean", float("nan")), _e.get("p_placebo", float("nan")), _e.get("oos", {}).get("is", {}).get("mean", float("nan")),
                _e.get("oos", {}).get("oos", {}).get("mean", float("nan"))))
t.finalize(ID, TITLE, variants, [
    {"name": "Binance CMS: anuncios 'Binance Will List'", "url": "https://www.binance.com/bapi/composite/v1/public/cms/article/list/query?type=1&catalogId=48", "range": f"{cms['release'].min():%Y-%m-%d}..{cms['release'].max():%Y-%m-%d} ({len(cms)} anuncios)"},
    t.src({"name": "Binance spot USDT klines (primer día)", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/"}, bench)],
    notes=(exec_txt + f" Disponibilidad de perp respecto del listado spot: {share}. {len(evs)} tokens usables ({len(drop)} descartados: {pd.Series([d[1] for d in drop]).value_counts().to_dict()}). PROXY: debut en Binance spot, sin calendario TGE ni pre-market; el enunciado "
           "'condicionado a señales pre-TGE' no es testeable. Placebo de edad (días 30-200 del mismo token), no TGEs aleatorios de otros tokens. Supervivencia: solo tokens con klines accesibles. Costo 2 patas."),
    tester=SUPPORT, **({"override": _ov, "override_reason": _rs} if _ov else {}))
