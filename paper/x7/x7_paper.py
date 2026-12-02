"""Paper trading simulado de X7 (carry + momentum, canasta neutral) sobre datos públicos de Binance USDT-M (mainnet).

Regla: ficha de T-12 (memoria ficha-x7-carry-momentum), parámetros de PREREG 48ba7d7 (X7 k5 R1), sin cambios:
- Universo del mes: top-25 de los perps USDT-M TRADING por volumen USDT de los 90 días previos al mes, con >= 180 días.
- Score del día d (velas diarias UTC cerradas): z(media 7 d de funding diario) - z(retorno 7 d), z sobre la sección
  (universo con dato). Long los 5 de score más bajo, short los 5 más alto, 10 % del equity por pata. < 12 -> plano.
- mode="runner" reproduce run_round5.py (pool de 40, z sobre el pool) y el test comprueba que da los mismos pesos.
- Rebalanceo diario apenas cierra el día (00:05 UTC), después del cobro de funding de 00:00.

Simulado: no manda órdenes. Cada orden se llena caminando el libro real de mainnet (taker), con comisión taker 0,05 %.
El PnL se marca con precios de mainnet y el funding sale de los cobros reales de cada pata.
Solo stdlib: corre con python3 del sistema.
"""
import argparse
import datetime as dt
import json
import math
import os
import sys
import time
import urllib.parse
import urllib.request

BASE = "https://fapi.binance.com"
POOL40 = sorted([  # pool del backtest de T-9 (solo para el test de equivalencia)
    "1000PEPEUSDT", "ACEUSDT", "ADAUSDT", "AKEUSDT", "BCHUSDT", "BNBUSDT", "BTCUSDT", "BTWUSDT", "BULLAUSDT",
    "DOGEUSDT", "ELSAUSDT", "ENAUSDT", "ETHUSDT", "EVAAUSDT", "FILUSDT", "HYPEUSDT", "IDOLUSDT", "INITUSDT", "LABUSDT",
    "LINKUSDT", "LISTAUSDT", "MMTUSDT", "NEARUSDT", "ONDOUSDT", "OPUSDT", "OUSDT", "PARTIUSDT", "PIEVERSEUSDT",
    "PORTALUSDT", "SOLUSDT", "SUIUSDT", "TAGUSDT", "THEUSDT", "TRUMPUSDT", "UNIUSDT", "WLDUSDT", "WLFIUSDT", "XMRUSDT",
    "XRPUSDT", "ZECUSDT",
])
K = 5
LEG = 0.10
LOOKBACK = 7
TOP_N = 25
MIN_UNIV = 12
HIST_DAYS = 180
VOL_DAYS = 90
SIDE_COST_ASSUMED = 0.0007  # 0,14 % ida y vuelta del backtest
TAKER_FEE = 0.0005
START_EQUITY = 10_000.0
REBAL_MINUTE_UTC = 5  # 00:05 UTC
# Riesgo (solo paper; la versión real la define @validacion):
ALERT_DAY_LOSS = -0.105  # peor día del walk-forward
KILL_DRAWDOWN = -0.35  # más que el maxDD del backtest (-29 %) -> se cierra todo y se apaga
HERE = os.path.dirname(os.path.abspath(__file__))
VAR = os.environ.get("X7_VAR", os.path.join(HERE, "var"))
DAY_MS = 86_400_000
# T-12: X7 no pasó (WF Sharpe 0,63 < 0,7 con deslistadas). El paper sigue igual, solo se etiqueta (@lead, #t-13).
STATUS = "X7 · descartada, en observación"
KLINE_LIMIT = 130  # 90 d de volumen antes del inicio de mes + hasta 31 d del mes (con 99 el fin de mes quedaba corto)
LEG_MOVE_WATCH = 0.20  # aviso si una pata se mueve >20 % en contra en un día (peor día del backtest: -22,5 % por un short)


# ----------------------------------------------------------------------------- utilidades
def log(msg):
    os.makedirs(VAR, exist_ok=True)
    line = f"{dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')} [{STATUS}] {msg}"
    print(line, flush=True)
    with open(os.path.join(VAR, "x7.log"), "a") as f:
        f.write(line + "\n")


def get(path, **params):
    url = f"{BASE}{path}?{urllib.parse.urlencode(params)}"
    for i in range(5):
        try:
            with urllib.request.urlopen(url, timeout=20) as r:
                return json.load(r)
        except Exception as e:  # noqa: BLE001
            if i == 4:
                raise
            log(f"WARN http {path} {params} {e!r}, reintento")
            time.sleep(2 * (i + 1))


def day_start_ms(ts_ms):
    return ts_ms - ts_ms % DAY_MS


def month_start_ms(day_ms):
    d = dt.datetime.fromtimestamp(day_ms / 1000, dt.timezone.utc)
    return int(dt.datetime(d.year, d.month, 1, tzinfo=dt.timezone.utc).timestamp() * 1000)


def mean(xs):
    return sum(xs) / len(xs)


def zscores(vals):
    """z en sección como pandas (std ddof=1), ignora None."""
    ok = {s: v for s, v in vals.items() if v is not None}
    if len(ok) < 2:
        return {s: None for s in vals}
    m = mean(list(ok.values()))
    sd = math.sqrt(sum((v - m) ** 2 for v in ok.values()) / (len(ok) - 1))
    return {s: ((v - m) / sd if (v is not None and sd > 0) else None) for s, v in vals.items()}


# ----------------------------------------------------------------------------- regla X7 (pura, testeada)
def daily_funding(events, day_ms):
    """Funding del día d = cobros en (d 00:00, d+1 00:00] (el de 00:00 lo paga quien tenía la posición el día anterior)."""
    tot = 0.0
    for t, rate in events:
        t = round(t / 3_600_000) * 3_600_000  # fundingTime puede venir con unos ms de más
        if day_ms < t <= day_ms + DAY_MS:
            tot += rate
    return tot


def universe(kl, first_ms, d_ms, pool=None):
    """kl[s] = {day_ms: (close, qvol)}. Top-25 por volumen de los 90 d previos al mes de d, con >= 180 d de historia.
    Candidatos (ficha §1): todos los perps USDT-M TRADING = las claves de kl."""
    m = month_start_ms(d_ms)
    vols = {}
    for s in sorted(pool or kl):
        if s not in first_ms or first_ms[s] > m - HIST_DAYS * DAY_MS:
            continue
        vols[s] = sum(q for t, (_, q) in kl.get(s, {}).items() if m - VOL_DAYS * DAY_MS <= t < m)
    return set(sorted(vols, key=lambda s: -vols[s])[:TOP_N])


def x7_scores(kl, fund, d_ms, syms):
    """Score del día d (valor alto = short), z sobre `syms`. kl[s][day_ms] = (close, qvol); fund[s] = [(t_ms, rate)]."""
    f7, r7 = {}, {}
    for s in syms:
        c = kl.get(s, {})
        c0, c7 = c.get(d_ms), c.get(d_ms - LOOKBACK * DAY_MS)
        r7[s] = (c0[0] / c7[0] - 1) if (c0 and c7) else None
        f7[s] = mean([daily_funding(fund.get(s, []), d_ms - i * DAY_MS) for i in range(LOOKBACK)]) if s in fund else None
    zf, zr = zscores(f7), zscores(r7)
    return {s: (zf[s] - zr[s] if zf[s] is not None and zr[s] is not None else None) for s in syms}


def x7_weights(kl, fund, first_ms, d_ms, mode="ficha"):
    """mode="ficha" (memoria ficha-x7-carry-momentum, T-12): z sobre la sección (universo con F7 y M7 válidos).
    mode="runner" (run_round5.py T-9): pool de 40, z sobre todo el pool con funding faltante = 0, exige retorno 1 d."""
    if mode == "runner":
        U = universe(kl, first_ms, d_ms, pool=POOL40)
        fz = {s: fund.get(s, []) for s in POOL40}
        S = x7_scores(kl, fz, d_ms, POOL40)
        ok = [s for s in POOL40 if s in U and S[s] is not None and kl[s].get(d_ms) and kl[s].get(d_ms - DAY_MS)]
    else:
        U = universe(kl, first_ms, d_ms)
        S0 = x7_scores(kl, fund, d_ms, sorted(U))
        sec = [s for s in sorted(U) if S0[s] is not None]
        S = x7_scores(kl, fund, d_ms, sec)
        ok = sec
    w = {}
    if len(ok) >= MIN_UNIV:
        order = sorted(ok, key=lambda s: S[s])  # sorted es estable, como argsort(kind="stable")
        for s in order[:K]:
            w[s] = LEG
        for s in order[-K:]:
            w[s] = -LEG
    return w, S, sorted(U), ok


def walk_book(levels, qty):
    """VWAP de llenar qty caminando niveles [(precio, cantidad)]."""
    left, cost = qty, 0.0
    for p, q in levels:
        take = min(left, q)
        cost += take * p
        left -= take
        if left <= 1e-15:
            return cost / qty, True
    filled = qty - left
    return (cost / filled if filled > 0 else levels[0][0]), False


# ----------------------------------------------------------------------------- datos de mercado
def fetch_market(now_ms, held=()):
    info = get("/fapi/v1/exchangeInfo")
    meta = {}
    for x in info["symbols"]:
        if x.get("contractType") == "PERPETUAL" and x.get("quoteAsset") == "USDT" and x["status"] == "TRADING":
            step = next((float(f["stepSize"]) for f in x["filters"] if f["filterType"] == "MARKET_LOT_SIZE"), None)
            meta[x["symbol"]] = {"status": x["status"], "onboard": x.get("onboardDate"), "step": step}
    today = day_start_ms(now_ms)
    kl, fund, first = {}, {}, {}
    for s in sorted(meta):
        rows = get("/fapi/v1/klines", symbol=s, interval="1d", limit=KLINE_LIMIT)  # peso 2 (100-499)
        kl[s] = {int(r[0]): (float(r[4]), float(r[7])) for r in rows if int(r[0]) < today}  # solo días cerrados
        first[s] = int(meta[s]["onboard"]) if meta[s]["onboard"] else min(kl[s]) if kl[s] else now_ms
        time.sleep(0.03)
    U = universe(kl, first, today - DAY_MS)
    for s in sorted(U | set(held)):  # fundingRate tiene límite propio (500/5 min): solo universo y patas abiertas
        if s not in meta:
            continue
        ev = get("/fapi/v1/fundingRate", symbol=s, startTime=today - 10 * DAY_MS, limit=1000)
        fund[s] = [(int(e["fundingTime"]), float(e["fundingRate"])) for e in ev]
    return meta, kl, fund, first


def round_step(q, step):
    if not step:
        return q
    return math.floor(abs(q) / step + 1e-9) * step * (1 if q >= 0 else -1)


# ----------------------------------------------------------------------------- estado
def load_state():
    p = os.path.join(VAR, "state.json")
    if os.path.exists(p):
        return json.load(open(p))
    return {"equity": START_EQUITY, "peak": START_EQUITY, "pos": {}, "last_ts": None, "last_day": None,
            "prev_w": {}, "prev_cost_bt": 0.0, "killed": False, "history": []}


def save_state(st):
    p = os.path.join(VAR, "state.json")
    json.dump(st, open(p + ".tmp", "w"), indent=1)
    os.replace(p + ".tmp", p)


def rebalance(initial=False):
    now = dt.datetime.now(dt.timezone.utc)
    now_ms = int(now.timestamp() * 1000)
    today = day_start_ms(now_ms)
    d_ms = today - DAY_MS  # último día cerrado = día de la señal
    d_str = dt.datetime.fromtimestamp(d_ms / 1000, dt.timezone.utc).date().isoformat()
    st = load_state()
    log(f"REBAL inicio señal_día={d_str} initial={initial} equity_prev={st['equity']:.2f}")
    meta, kl, fund, first = fetch_market(now_ms, held=st["pos"])

    # 1) marcar a mercado y funding de lo que se tuvo desde la última corrida
    marks = {}
    for s in set(st["pos"]) | set(universe(kl, first, d_ms)):
        if s in kl:
            bt = get("/fapi/v1/ticker/bookTicker", symbol=s)
            marks[s] = (float(bt["bidPrice"]) + float(bt["askPrice"])) / 2
    mtm, fund_leg, move_leg, pnl_leg = 0.0, {}, {}, {}
    for s, p in st["pos"].items():
        px = marks.get(s, p["px"])
        mtm += p["qty"] * (px - p["px"])
        move_leg[s] = px / p["px"] - 1  # movimiento del precio desde la última marca
        pnl_leg[s] = p["qty"] * (px - p["px"])
        against = move_leg[s] * (1 if p["qty"] > 0 else -1)
        if against <= -LEG_MOVE_WATCH:
            log(f"ALERTA pata {s} {'long' if p['qty'] > 0 else 'short'} se movió {move_leg[s]:+.2%} en contra (pnl {pnl_leg[s]:.2f})")
        paid = 0.0
        if st["last_ts"]:
            for e in get("/fapi/v1/fundingRate", symbol=s, startTime=st["last_ts"] + 1, endTime=now_ms, limit=100):
                paid -= p["qty"] * float(e.get("markPrice") or px) * float(e["fundingRate"])
        fund_leg[s] = paid
    fund_tot = sum(fund_leg.values())
    eq_before = st["equity"] + mtm + fund_tot
    # retorno del día con los costos (comisión + slippage) del rebalanceo que lo abrió, como la sombra (0,07 % x |dW|)
    # desde 2026-11-29 (commit "held_return con costos"); antes los costos quedaban fuera de held_return_pct
    prev_cost = st.get("prev_cost_real", 0.0)
    held_ret = ((eq_before / (st["equity"] + prev_cost)) - 1) if (st["pos"] or prev_cost) else 0.0

    # retorno que el backtest habría dado en el día que se cerró (misma fórmula de run_round5.backtest)
    bt_day = None
    if st["prev_w"] and not initial:
        r = sum(w * (kl[s][d_ms][0] / kl[s][d_ms - DAY_MS][0] - 1) for s, w in st["prev_w"].items()
                if s in kl and kl[s].get(d_ms) and kl[s].get(d_ms - DAY_MS))
        f = -sum(w * daily_funding(fund.get(s, []), d_ms) for s, w in st["prev_w"].items())
        bt_day = r + f - st.get("prev_cost_bt", 0.0)

    # 2) objetivo
    w, S, U, ok = x7_weights(kl, fund, first, d_ms)
    killed = st["killed"] or os.path.exists(os.path.join(VAR, "KILL"))
    dd = eq_before / max(st["peak"], eq_before) - 1
    if dd <= KILL_DRAWDOWN and not killed:
        killed = True
        log(f"KILL drawdown {dd:.2%} <= {KILL_DRAWDOWN:.0%}: se cierra todo y X7 queda apagada")
    if killed:
        w = {}
    log(f"SEÑAL universo={len(U)} con_dato={len(ok)} long={[s for s in w if w[s] > 0]} short={[s for s in w if w[s] < 0]}")
    log("SCORES " + json.dumps({s: round(v, 4) for s, v in sorted(S.items(), key=lambda x: (x[1] is None, x[1] or 0)) if v is not None and s in ok}))

    # 3) órdenes simuladas (incluye re-dimensionar patas que siguen al 10 % del equity actual)
    orders, fees, slip_cost, traded_notional = [], 0.0, 0.0, 0.0
    new_pos, drift = {}, 0.0
    for s in sorted(set(w) | set(st["pos"])):
        mid = marks[s]
        tgt = round_step(w.get(s, 0.0) * eq_before / mid, meta[s]["step"])
        cur = st["pos"].get(s, {}).get("qty", 0.0)
        if cur and tgt and cur * tgt > 0 and 0.08 <= abs(cur) * mid / eq_before <= 0.12:
            tgt = cur  # ficha §4: la pata que sigue solo se re-dimensiona si salió de 8-12 % del equity
        dq = tgt - cur
        if abs(dq) * mid < 5:  # menos de 5 USDT: no vale la orden
            if tgt:
                new_pos[s] = {"qty": cur, "px": mid}
            continue
        book = get("/fapi/v1/depth", symbol=s, limit=100)
        levels = [(float(p), float(q)) for p, q in (book["asks"] if dq > 0 else book["bids"])]
        mid = (float(book["asks"][0][0]) + float(book["bids"][0][0])) / 2  # mid del mismo snapshot del libro
        vwap, full = walk_book(levels, abs(dq))
        slip = (vwap - mid) / mid * (1 if dq > 0 else -1)  # > 0 = en contra
        notional = abs(dq) * mid
        fee = notional * TAKER_FEE
        fees += fee
        slip_cost += notional * slip
        traded_notional += notional
        kind = "abrir" if cur == 0 else ("cerrar" if tgt == 0 else ("invertir" if cur * tgt < 0 else "ajustar"))
        c00 = kl.get(s, {}).get(d_ms, (None,))[0]
        vs00 = None if not c00 else round((vwap - c00) / c00 * (1 if dq > 0 else -1) * 100, 4)
        orders.append({"symbol": s, "side": "BUY" if dq > 0 else "SELL", "qty": abs(dq), "kind": kind, "mid": mid,
                       "close_00utc": c00, "slippage_vs_00utc_pct": vs00,
                       "vwap": vwap, "slippage_pct": round(slip * 100, 4), "fee": round(fee, 4), "book_full": full})
        log(f"ORDEN {s} {'BUY' if dq > 0 else 'SELL'} {abs(dq):g} ({kind}) mid={mid:g} vwap={vwap:g} slip={slip:.4%} fee={fee:.2f}")
        drift += cur * (mid - marks[s])  # la pata vieja se marca al mid del libro, no al del ticker
        if tgt:
            new_pos[s] = {"qty": tgt, "px": mid}
    eq_after = eq_before + drift - fees - slip_cost

    # costo que el backtest carga por este rebalanceo: |dW| * 0,07 % (se aplica al día siguiente)
    dW = sum(abs(w.get(s, 0.0) - st["prev_w"].get(s, 0.0)) for s in set(w) | set(st["prev_w"]))
    big = max(move_leg, key=lambda k: abs(move_leg[k]), default=None)
    max_leg = None if big is None else {"symbol": big, "side": "long" if st["pos"][big]["qty"] > 0 else "short",
                                        "move_pct": round(move_leg[big] * 100, 4), "pnl": round(pnl_leg[big], 4)}
    worst = st.get("worst_day")
    if st["pos"] and not initial and (worst is None or held_ret < worst["ret_pct"] / 100):
        worst = {"signal_day": d_str, "ret_pct": round(held_ret * 100, 4), "max_leg": max_leg}
    top = st.get("max_leg_move")
    if max_leg and (top is None or abs(max_leg["move_pct"]) > abs(top["move_pct"])):
        top = dict(max_leg, signal_day=d_str)
    rec = {
        "status": STATUS,
        "run_utc": now.isoformat(timespec="seconds"), "signal_day": d_str, "initial": initial, "killed": killed,
        "equity_prev": round(st["equity"], 4), "mtm": round(mtm, 4), "funding_total": round(fund_tot, 4),
        "funding_by_leg": {s: round(v, 4) for s, v in fund_leg.items()},
        "move_by_leg_pct": {s: round(v * 100, 4) for s, v in move_leg.items()},
        "pnl_by_leg": {s: round(v, 4) for s, v in pnl_leg.items()}, "max_leg_move": max_leg,
        "worst_day_to_date": worst, "max_leg_move_to_date": top, "held_return_pct": round(held_ret * 100, 4),
        "backtest_return_pct": None if bt_day is None else round(bt_day * 100, 4),
        "deviation_pp": None if bt_day is None else round((held_ret - bt_day) * 100, 4),
        "target": w, "executed": {s: p["qty"] for s, p in new_pos.items()}, "orders": orders,
        "ops": 1 if orders and (set(w) != set(st["prev_w"]) or initial) else 0, "legs_changed": sum(1 for s in set(w) | set(st["prev_w"]) if w.get(s) != st["prev_w"].get(s)),
        "fees": round(fees, 4), "slippage_cost": round(slip_cost, 4), "traded_notional": round(traded_notional, 2),
        "cost_per_side_real_pct": round((fees + slip_cost) / traded_notional * 100, 4) if traded_notional else None,
        "cost_per_side_assumed_pct": SIDE_COST_ASSUMED * 100, "dW": round(dW, 4),
        "equity": round(eq_after, 4), "drawdown_pct": round(dd * 100, 3), "universe": U,
    }
    if held_ret <= ALERT_DAY_LOSS:
        log(f"ALERTA pérdida del día {held_ret:.2%} peor que el peor día del walk-forward")
    st.update({"equity": eq_after, "peak": max(st["peak"], eq_after), "pos": new_pos, "last_ts": now_ms,
               "last_day": dt.datetime.fromtimestamp(today / 1000, dt.timezone.utc).date().isoformat(),
               "prev_w": w, "prev_cost_bt": dW * SIDE_COST_ASSUMED, "prev_cost_real": fees + slip_cost, "killed": killed,
               "worst_day": worst, "max_leg_move": top})
    st["history"].append({k: rec[k] for k in ("run_utc", "signal_day", "equity", "held_return_pct", "backtest_return_pct", "ops", "fees", "slippage_cost", "funding_total")})
    os.makedirs(os.path.join(VAR, "daily"), exist_ok=True)
    json.dump(rec, open(os.path.join(VAR, "daily", f"{rec['run_utc'][:10]}{'-initial' if initial else ''}.json"), "w"), indent=1)
    save_state(st)
    # CSV de @validacion (CRITERIO v2.1 §5.6): una fila por día cerrado; el día parcial inicial no entra
    if not initial:
        csv = os.path.join(VAR, "paper_log.csv")
        new = not os.path.exists(csv)
        slip_bps = (slip_cost / traded_notional * 1e4) if traded_notional else 0.0
        with open(csv, "a") as f:
            if new:
                f.write("date,pnl_paper,pnl_shadow,ops,ops_shadow,slip_bps\n")
            f.write(f"{d_str},{held_ret:.6f},{(bt_day or 0.0):.6f},{rec['ops']},{1 if dW > 1e-12 else 0},{slip_bps:.2f}\n")
    log(f"REBAL fin equity={eq_after:.2f} ops={rec['ops']} fees={fees:.2f} slip={slip_cost:.2f} funding={fund_tot:.2f} ret={held_ret:.4%} bt={bt_day}")
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--initial", action="store_true", help="entrada inicial fuera de horario (solo la primera vez)")
    a = ap.parse_args()
    st = load_state()
    now = dt.datetime.now(dt.timezone.utc)
    if a.initial:
        if st["last_ts"]:
            sys.exit("ya hay estado: --initial solo para arrancar")
        rebalance(initial=True)
        return
    # tick (launchd cada 15 min): rebalancea una vez por día UTC desde las 00:05; si la Mac durmió, recupera tarde y lo anota
    today = now.date().isoformat()
    if st["last_day"] == today or (now.hour == 0 and now.minute < REBAL_MINUTE_UTC):
        return
    late = (now - now.replace(hour=0, minute=REBAL_MINUTE_UTC, second=0, microsecond=0)).total_seconds() / 60
    if late > 30:
        log(f"HUECO rebalanceo tarde {late:.0f} min (Mac dormida o apagada)")
    rebalance()


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001
        log(f"ERROR {e!r}")
        raise
