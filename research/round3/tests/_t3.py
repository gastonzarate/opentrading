"""Helpers comunes de T3 (macro / TradFi / calendario). No es una hipótesis."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from harness import battery, verdict  # noqa: E402,F401
from harness.align import asof, realized_vol  # noqa: E402,F401
from harness.data import binance  # noqa: E402

SRC_BINANCE = {"name": "Binance spot BTCUSDT klines", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/BTCUSDT/"}
SRC_FUND = {"name": "Binance USDT-M fundingRate BTCUSDT",
            "url": "https://data.binance.vision/?prefix=data/futures/um/monthly/fundingRate/BTCUSDT/"}
SRC_YAHOO = lambda sym: {"name": f"Yahoo Finance chart {sym}", "url": f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}"}  # noqa: E731
TESTER = "T3"


def btc(interval="1d"):
    return binance.klines("BTCUSDT", interval, "spot")["close"]


def funding():
    return binance.funding_rate("BTCUSDT", "um")


def rng(s):
    return f"{s.index[0]:%Y-%m-%d}..{s.index[-1]:%Y-%m-%d}"


def src(base, s):
    d = dict(base)
    d["range"] = rng(s)
    return d


def absmove_clock(close):
    """Reloj sintético P=exp(cumsum|r|): forward_return(P,t,h) = suma de |r| en (t,t+h] = movimiento absoluto
    realizado. Permite pasar la batería de IC a hipótesis sobre VOLATILIDAD."""
    r = np.log(close).diff().abs().fillna(0.0)
    return np.exp(r.cumsum())


def prior_absmove(close, window):
    """Movimiento absoluto realizado de las últimas `window` barras (conocido en t): control por vol."""
    return np.log(close).diff().abs().rolling(window).sum()


def vol_continuous(signal, close, horizons, bars_per_h, **kw):
    """battery.continuous sobre el reloj de movimiento absoluto. bars_per_h: {horizonte: n barras} para el control
    de vol previa del mismo largo. El 'partial' usado por el veredicto pasa a ser el que controla vol rv + vol previa."""
    clock = absmove_clock(close)
    ctrl = {f"prior_abs_{h}": prior_absmove(close, n) for h, n in bars_per_h.items()}
    res = battery.continuous(signal, clock, horizons, controls=ctrl, **kw)
    for h in horizons:
        hr = res["horizons"][h]
        if hr.get("partial_all_controls"):
            hr["partial"] = hr["partial_all_controls"]
    res["vol_target"] = True
    return res


def finalize(hid, title, variants, data_sources, notes, vol_type=False, **kw):
    """write_result; si la hipótesis es de volatilidad (sin P&L direccional) y TODO lo demás pasa, EDGE por override."""
    auto, reasons, checks = verdict.auto_verdict(next(v for v in variants if v.get("primary"))["result"], len(variants))
    override = reason = None
    if vol_type and auto == verdict.WEAK and checks.get("p_adj_bonferroni", 1) < 0.05 and checks.get("sign_matches_mechanism") \
            and checks.get("oos_ok") and checks.get("vol_ok") and not checks.get("pnl_ok"):
        override, reason = verdict.EDGE, ("hipótesis de volatilidad/régimen: no hay regla direccional con P&L; el resto de "
                                          "criterios (Bonferroni, signo, OOS, control de vol previa) se cumple")
    tester = kw.pop("tester", TESTER)
    if "override" in kw:
        override, reason = kw.pop("override"), kw.pop("override_reason")
    doc = verdict.write_result(hid, title, variants=variants, data_sources=data_sources, notes=notes, tester=tester,
                               override=override, override_reason=reason, **kw)
    print(hid, doc["verdict"], doc["verdict_reasons"])
    for v in variants:
        print("  ", v["name"], verdict.summarize(v["result"]))
    return doc


def last_fridays(first=2017, last=2026, hour_utc=8):
    out = []
    for y in range(first, last + 1):
        for m in range(1, 13):
            d = pd.Timestamp(year=y, month=m, day=1) + pd.offsets.MonthEnd(0)
            while d.dayofweek != 4:
                d -= pd.Timedelta("1D")
            out.append((d, m % 3 == 0))
    ts = pd.DatetimeIndex([d + pd.Timedelta(hours=hour_utc) for d, _ in out]).tz_localize("UTC").as_unit("ns")
    q = np.array([flag for _, flag in out])
    return ts, q


def calendars_all():
    """Eventos de calendario conocidos de antemano (UTC). fomc: reuniones programadas (14:00 ET)."""
    from harness.data import calendars, macro_cal
    fm = calendars.fomc_meetings(2017)
    fomc = pd.DatetimeIndex(fm[(fm["kind"] == "scheduled") & fm["announce_at"].notna()]["announce_at"]).as_unit("ns")
    exp, isq = last_fridays()
    return {"fomc": fomc, "cpi": macro_cal.release_times("cpi"), "nfp": macro_cal.release_times("nfp"),
            "witch": macro_cal.triple_witching(), "expiry_m": exp, "expiry_q": exp[isq]}


def cme_front_basis():
    """Basis del futuro CME BTC front (Yahoo BTC=F, continuo) contra spot Binance, y días a vencimiento.

    Causalidad: la sesión Globex cierra a las 17:00 ET (16:00 CT); el precio de Yahoo del día se conoce desde ahí
    (+5 min de margen). Spot = cierre de la vela 1h de Binance a las 17:00 ET. Vencimiento = último viernes del mes
    (CME BTC mensual). DTE desde la fecha de la sesión. Sin los precios de cada contrato por separado, el contrato front
    se asume el del próximo último viernes >= sesión (Yahoo rota en el vencimiento).
    Devuelve DataFrame indexado por available_at con columnas fut, spot, basis=ln(F/S), dte, ann=basis*365/dte.
    """
    from harness.data import tradfi
    d = tradfi.daily("BTC=F")
    sess = d.index.tz_convert("America/New_York").normalize().tz_localize(None)  # fecha de sesión
    av = (sess + pd.Timedelta("17h05m")).tz_localize("America/New_York", ambiguous="NaT", nonexistent="NaT").tz_convert("UTC")
    out = pd.DataFrame({"fut": d["close"].to_numpy(), "sess": sess}, index=av).dropna()
    out = out[~out.index.isna()]
    out.index = out.index.as_unit("ns")
    spot = asof(btc("1h"), out.index - pd.Timedelta("5min"))
    out["spot"] = spot.to_numpy()
    ex = pd.DatetimeIndex([x.tz_localize(None).normalize() for x in last_fridays(2017, 2027)[0]])
    pos = ex.searchsorted(out["sess"].to_numpy(), side="left")
    nxt = ex[np.clip(pos, 0, len(ex) - 1)]
    out["dte"] = (nxt - pd.DatetimeIndex(out["sess"])).days
    out["basis"] = np.log(out["fut"] / out["spot"])
    out["ann"] = out["basis"] * 365.0 / out["dte"].where(out["dte"] > 0)
    out["expiry"] = nxt
    return out.dropna(subset=["spot"])


INDEX_ATTEMPTS = [
    {"source": "CoinDesk Indices (CoinDesk 20 / CD5) — anuncios y metodología", "url": "https://indices.coindesk.com/insights-and-announcements",
     "result": "200 OK pero sin anuncios de reconstitución con fechas ni histórico de constituyentes (0 coincidencias 'reconstitution'); CD20 rebalancea trimestral y CD5 trimestral según la home; el histórico de composición es dato licenciado", "price": "licencia de datos CoinDesk Indices (sin precio público)"},
    {"source": "CoinDesk Data API (data-api.coindesk.com) — composición histórica", "url": "https://data-api.coindesk.com/index/cc/v1/historical/days",
     "result": "HTTP 401 sin API key (tier gratuito no incluye constituyentes de índices)", "price": "plan de pago no cotizado públicamente"},
    {"source": "Bitwise 10 Crypto Index (BITW) — holdings vía Wayback Machine", "url": "https://web.archive.org/cdx/search/cdx?url=bitwiseinvestments.com/crypto-funds/bitw",
     "result": "40 snapshots 2021-11→2025-12, solo 13 con tabla de holdings legible (2022-05→2024-01) y huecos de 1-4 meses: ~8 cambios de constituyentes, la mayoría vaivenes Cosmos/Chainlink en el puesto 10; no se pueden fechar anuncio ni ejecución (rebalanceo mensual), sin fecha no hay event-study causal", "price": "gratis"},
    {"source": "MarketVector Digital Assets — metodología e histórico", "url": "https://www.marketvector.com/indexes/digital-assets",
     "result": "HTTP 403", "price": "n/d"},
    {"source": "CF Benchmarks (CME CF indices) — constituyentes y calendario", "url": "https://www.cfbenchmarks.com/data/indices/BRR",
     "result": "200 OK pero SPA con precios actuales de BRR; sin descarga histórica de composición ni calendario de rebalanceos de CF Digital Asset indices", "price": "datos históricos por licencia CF Benchmarks"},
    {"source": "Grayscale/Bitwise/otros fondos indexados — comunicados de rebalanceo", "url": "https://bitwiseinvestments.com/crypto-funds/bitw",
     "result": "la página muestra solo la cartera vigente (en snapshots recientes la tabla no se renderiza en Wayback); no hay feed de anuncios de rebalanceo", "price": "gratis"},
]


def pooled_event(events, series_by_key, bench, h_days, expected_sign=1, n_placebo=5000, seed=0, cost_leg=0.0008, oos_frac=0.6, vol_win=30, start_days=0):
    """Event-study agrupado sobre varios activos, retorno RELATIVO a un benchmark (p. ej. token/BTC).

    events: DataFrame con columnas key, avail (UTC, instante en que el evento es público). series_by_key: {key: Serie de
    cierre diario del activo (índice = fin de vela)}. bench: Serie de cierre diario del benchmark.
    Entrada: primer fin de vela >= avail (nunca antes de que sea público). CAR = ln(rel[t+h]) − ln(rel[t]).
    Placebo: por evento, una entrada aleatoria del MISMO activo con régimen de benchmark igual (bench > SMA200) cuya
    ventana no toque ventanas de eventos de ese activo; media sobre eventos; n_placebo réplicas.
    start_days: desplazamiento de la entrada respecto del primer cierre >= avail (negativo = ventana previa, diagnóstico ex post no operable).
    Si events trae columna 'sign' (+1 alta / −1 baja) el CAR se multiplica por ese signo (long entrantes / short salientes).
    Devuelve un dict compatible con verdict (kind='event').
    """
    from harness.align import regime as _reg
    rng = np.random.default_rng(seed)
    reg = _reg(bench, 200)
    H = pd.Timedelta(days=h_days)
    rows, cand = [], {}
    for k, s in series_by_key.items():
        rel = np.log(s / bench.reindex(s.index)).dropna()
        if len(rel) < 300:
            continue
        idx = rel.index
        ev = events[events["key"] == k]
        ents, sg = [], {}
        sgn_col = ev["sign"].to_numpy() if "sign" in ev.columns else np.ones(len(ev))
        for a, sgn_v in zip(ev["avail"], sgn_col):
            pos = idx.searchsorted(a, side="left") + start_days
            if pos + h_days >= len(idx) or pos < vol_win + 1 or (idx[pos - start_days] - a) > pd.Timedelta("2D"):
                continue
            ents.append(pos); sg[pos] = sgn_v
        ents = sorted(set(ents))
        if not ents:
            continue
        ep = np.array(ents)
        rv = rel.diff().rolling(vol_win).std().to_numpy()
        car_all = (rel.shift(-h_days) - rel).to_numpy()
        regv = reg.reindex(idx, method="ffill").to_numpy()
        ok = np.isfinite(car_all)
        clash = np.zeros(len(idx), bool)
        for p in ep:
            clash[max(0, p - h_days):p + h_days + 1] = True
        cmask = ok & ~clash & np.isfinite(regv) & np.isfinite(rv)
        cand[k] = (np.where(cmask)[0], car_all, regv, rv)
        for p in ep:
            if ok[p] and np.isfinite(regv[p]) and np.isfinite(rv[p]) and rv[p] > 0:
                rows.append({"key": k, "t": idx[p], "car": sg[p] * car_all[p], "reg": regv[p], "rv": rv[p], "sgn": sg[p]})
    ev = pd.DataFrame(rows).sort_values("t").reset_index(drop=True)
    n = len(ev)
    if n < 8:
        return {"kind": "event", "error": f"eventos insuficientes (n={n})", "n_events": n, "expected_sign": expected_sign}

    def test(sub, norm=False):
        sub = sub.reset_index(drop=True)
        vals = (sub["car"] / (sub["rv"] * np.sqrt(h_days))).to_numpy() if norm else sub["car"].to_numpy()
        pools = []
        for _, r in sub.iterrows():
            ix, car, regv, rv = cand[r["key"]]
            m = ix[regv[ix] == r["reg"]]
            if len(m) == 0:
                m = ix
            v = r["sgn"] * car[m] / (rv[m] * np.sqrt(h_days)) if norm else r["sgn"] * car[m]
            pools.append(v[np.isfinite(v)])
        null = np.mean([rng.choice(p, size=n_placebo) for p in pools], axis=0)
        mval, c = float(np.mean(vals)), float(np.mean(null))
        p_two = (1 + np.sum(np.abs(null - c) >= abs(mval - c) - 1e-15)) / (1 + n_placebo)
        p_one = (1 + np.sum(expected_sign * null >= expected_sign * mval - 1e-15)) / (1 + n_placebo)
        return {"mean": mval, "placebo_mean": c, "placebo_sd": float(np.std(null)), "p_placebo": float(p_two), "p_one_sided": float(p_one), "n": len(sub)}

    out = test(ev)
    out.update({"kind": "event", "window": [f"{start_days}D", f"{start_days + h_days}D"], "n_events": n, "n_candidates": int(sum(len(v[0]) for v in cand.values())),
                "expected_sign": expected_sign, "n_assets": int(ev["key"].nunique()),
                "hit_rate": float(np.mean(np.sign(ev["car"]) == expected_sign)), "median": float(ev["car"].median()),
                "by_asset": {k: [float(g["car"].mean()), int(len(g))] for k, g in ev.groupby("key")}})
    out["vol_normalized"] = test(ev, norm=True)
    cut = int(n * oos_frac)
    out["oos"] = {"is": test(ev.iloc[:cut]), "oos": {**test(ev.iloc[cut:]), "from": str(ev["t"].iloc[cut])}}
    net = expected_sign * ev["car"].to_numpy() - 2 * cost_leg
    span_y = max(1e-9, (ev["t"].iloc[-1] - ev["t"].iloc[0]).days / 365.25)
    per_year = n / span_y
    out["pnl"] = {"total": float(net.sum()), "sharpe": float(net.mean() / net.std(ddof=1) * np.sqrt(per_year)) if net.std() > 0 else 0.0,
                  "n_trades": int(n), "max_dd": float(np.min(np.cumsum(net) - np.maximum.accumulate(np.cumsum(net)))),
                  "ann_return": float(net.sum() / span_y), "by_regime": {}, "note": "P&L par token/benchmark, 2 patas x 0.08 % RT, tamaño fijo, por evento (aprox.)"}
    out["range"] = [str(ev["t"].iloc[0]), str(ev["t"].iloc[-1])]
    return out
