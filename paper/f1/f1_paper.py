"""Simulación (solo observación) de F1 TSMOM sobre datos públicos de Binance USDT-M (mainnet). Tarea T-34.

Regla congelada (memory/datos/f1-tsmom-ficha-paper.md = research/round4_hf/run_round8.py::f1(D, a=0.5), commit 1bea298;
sombra f1_shadow.py, commit fac89cd). Sin cambios:
- 6 pares fijos, velas 4h UTC cerradas. score = media de sign(r_n), n = 6, 18, 42, 84 velas. want = +1 si score >= 0,5,
  -1 si <= -0,5, si no 0 (0 también si faltan datos).
- sigma = std(ddof 1) de los 180 log-retornos 4h que terminan en i x sqrt(6); w = min(2, 0,02 / sigma) sobre capital/6.
  El peso se fija al entrar y no se rebalancea.
- Máquina de estados por par: en posición, held += 1; si want != lado o held >= 84 -> cerrar y NO entrar en la misma vela.
  Plano y want != 0 -> abrir con w de esa vela. Se ejecuta en el open de la vela siguiente.
- Órdenes (PREREG_7): post-only al mejor precio propio apenas cierra la vela, 5 min; lo que falte, taker.

Simulado: no manda órdenes ni usa claves. Modelo de llenado post-only (conservador, sin conocer la cola): se llena la
cantidad de aggTrades de mainnet que operaron ESTRICTAMENTE a través del precio límite dentro de los 5 min. El resto se
completa como taker caminando el libro real (depth 100). Comisiones VIP0: maker 0,02 %, taker 0,05 %. Funding real.
Capital de referencia fijo (PnL sumado, no compuesto). Solo stdlib.
"""
import argparse
import datetime as dt
import json
import math
import os
import subprocess
import sys
import time
import urllib.parse
import urllib.request

BASE = "https://fapi.binance.com"
PAIRS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "DOGEUSDT"]
HORIZONS = (6, 18, 42, 84)
A = 0.5
VOL_BARS, VOL_TARGET, W_CAP, MAX_HOLD = 180, 0.02, 2.0, 84
BAR_MS = 4 * 3_600_000
DAY_MS = 86_400_000
POST_ONLY_WAIT_MS = 5 * 60_000
MAKER_FEE, TAKER_FEE = 0.0002, 0.0005
COST_RT_ASSUMED = 0.00075  # ficha: 0,075 % ida y vuelta (0,036 %/pata vs mid, llenado maker 91 %)
FILL_ASSUMED = 0.91
CAPITAL = 10_000.0
# Riesgo (solo simulación; la regla no tiene stop salvo la salida a 84 velas):
ALERT_DAY_LOSS = -0.05
KILL_DRAWDOWN = -0.40  # maxDD IS -29,6 % -> si se pasa de -40 % se cierra todo y queda apagada
STATUS = "F1 · solo observación (no pasa §5.1, DSR 0,23)"
HERE = os.path.dirname(os.path.abspath(__file__))
VAR = os.environ.get("F1_VAR", os.path.join(HERE, "var"))
SHADOW_PY = os.path.expanduser("~/.cache/opentrading_round4/venv/bin/python")
SHADOW_DIR = os.path.expanduser("~/.cache/opentrading_round4/wt")
SHADOW_SCRIPT = "research/round4_hf/f1_shadow.py"
SHADOW_SHIM = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shadow_shim.py")  # evita TCC en ~/Documents


# ----------------------------------------------------------------------------- utilidades
def now_ms():
    return int(time.time() * 1000)


def iso(ms):
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).isoformat(timespec="seconds")


def log(msg):
    os.makedirs(VAR, exist_ok=True)
    line = f"{dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')} [{STATUS}] {msg}"
    print(line, flush=True)
    with open(os.path.join(VAR, "f1.log"), "a") as f:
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


# ----------------------------------------------------------------------------- regla F1 (pura, testeada)
def sign(x):
    return (x > 0) - (x < 0)


def signal(closes):
    """closes: cierres 4h hasta la vela i inclusive. Devuelve (want, w, score, sigma)."""
    n = len(closes)
    if n < max(HORIZONS) + 1 or n < VOL_BARS + 1:
        return 0, None, None, None
    c = closes[-1]
    score = sum(sign(c / closes[-1 - h] - 1) for h in HORIZONS) / len(HORIZONS)
    lr = [math.log(closes[j] / closes[j - 1]) for j in range(n - VOL_BARS, n)]
    m = sum(lr) / len(lr)
    sigma = math.sqrt(sum((x - m) ** 2 for x in lr) / (len(lr) - 1)) * math.sqrt(6)
    w = min(W_CAP, VOL_TARGET / sigma) if sigma > 0 else None
    want = 1 if score >= A else (-1 if score <= -A else 0)
    if w is None:
        want = 0
    return want, w, score, sigma


def step(pos, want, w):
    """Un cierre de vela para un par. pos = {'side','w','held'}. Devuelve (pos_nueva, acción) con acción en
    None | ('close', lado) | ('open', lado, w)."""
    side = pos.get("side", 0)
    if side:
        held = pos.get("held", 0) + 1
        if want != side or held >= MAX_HOLD:
            return {"side": 0, "w": 0.0, "held": 0}, ("close", side)
        return {"side": side, "w": pos["w"], "held": held}, None
    if want != 0:
        return {"side": want, "w": w, "held": 0}, ("open", want, w)
    return {"side": 0, "w": 0.0, "held": 0}, None


def maker_fill_qty(trades, side, limit_px, qty):
    """Post-only al mejor precio propio: cuenta solo lo operado estrictamente a través del límite (conservador).
    side +1 = compra (llena si alguien vende por debajo), -1 = venta. trades = [(precio, cantidad)]."""
    through = sum(q for p, q in trades if (p < limit_px if side > 0 else p > limit_px))
    return min(qty, through)


def walk_book(levels, qty):
    left, cost = qty, 0.0
    for p, q in levels:
        take = min(left, q)
        cost += take * p
        left -= take
        if left <= 1e-15:
            return cost / qty, True
    filled = qty - left
    return (cost / filled if filled > 0 else levels[0][0]), False


def round_step(x, stepsize):
    return round(math.floor(x / stepsize + 1e-9) * stepsize, 10)


# ----------------------------------------------------------------------------- mercado
def closed_klines(sym, t_now):
    k = get("/fapi/v1/klines", symbol=sym, interval="4h", limit=300)
    return [(int(r[0]), float(r[1]), float(r[4])) for r in k if int(r[6]) < t_now], k[-1]


def agg_trades(sym, t0, t1):
    out, params = [], {"symbol": sym, "startTime": t0, "endTime": t1, "limit": 1000}
    for _ in range(50):
        b = get("/fapi/v1/aggTrades", **params)
        out += [(float(x["p"]), float(x["q"])) for x in b if x["T"] <= t1]
        if len(b) < 1000 or b[-1]["T"] >= t1:
            break
        params = {"symbol": sym, "fromId": b[-1]["a"] + 1, "limit": 1000}
    return out


def steps():
    info = get("/fapi/v1/exchangeInfo")
    res = {}
    for x in info["symbols"]:
        if x["symbol"] in PAIRS:
            res[x["symbol"]] = next(float(f["stepSize"]) for f in x["filters"] if f["filterType"] == "MARKET_LOT_SIZE")
    return res


# ----------------------------------------------------------------------------- estado
def load_state():
    p = os.path.join(VAR, "state.json")
    if os.path.exists(p):
        with open(p) as f:
            return json.load(f)
    return None


def save_state(st):
    os.makedirs(VAR, exist_ok=True)
    tmp = os.path.join(VAR, "state.json.tmp")
    with open(tmp, "w") as f:
        json.dump(st, f, indent=1)
    os.replace(tmp, os.path.join(VAR, "state.json"))


def append_event(ev):
    os.makedirs(VAR, exist_ok=True)
    with open(os.path.join(VAR, "events.jsonl"), "a") as f:
        f.write(json.dumps(ev) + "\n")


def place(st, sym, kind, side_trade, qty, decision_px, bar_t, t):
    bt = get("/fapi/v1/ticker/bookTicker", symbol=sym)
    bid, ask = float(bt["bidPrice"]), float(bt["askPrice"])
    if decision_px is None:  # kill-switch: sin vela de decisión, se compara contra el mid
        decision_px = (bid + ask) / 2
    o = {"sym": sym, "kind": kind, "side": side_trade, "qty": qty, "decision_px": decision_px, "bar_t": bar_t,
         "t_place": t, "limit_px": bid if side_trade > 0 else ask, "mid_place": (bid + ask) / 2}
    st["pending"].append(o)
    log(f"ORDEN {sym} {kind} {'BUY' if side_trade > 0 else 'SELL'} qty={qty} post-only @ {o['limit_px']} "
        f"(decisión open vela {iso(bar_t)} = {decision_px})")


def resolve(st, o, t):
    sym, side, qty = o["sym"], o["side"], o["qty"]
    tr = agg_trades(sym, o["t_place"], o["t_place"] + POST_ONLY_WAIT_MS)
    qm = round(maker_fill_qty(tr, side, o["limit_px"], qty), 12)
    rest = qty - qm
    taker_px = None
    if rest > 1e-12:
        book = get("/fapi/v1/depth", symbol=sym, limit=100)
        lv = [(float(p), float(q)) for p, q in (book["asks"] if side > 0 else book["bids"])]
        taker_px, _ = walk_book(lv, rest)
    px = (qm * o["limit_px"] + rest * (taker_px or 0)) / qty
    fee = qm * o["limit_px"] * MAKER_FEE + rest * (taker_px or 0) * TAKER_FEE
    late = t - (o["t_place"] + POST_ONLY_WAIT_MS)
    fill = {**o, "t_fill": t, "maker_qty": qm, "taker_qty": rest, "taker_px": taker_px, "fill_px": px, "fee": fee,
            "maker_ratio": qm / qty, "slip_vs_decision": side * (px / o["decision_px"] - 1),
            "slip_vs_mid": side * (px / o["mid_place"] - 1), "late_ms": late}
    p = st["pos"][sym]
    st["fees"] += fee
    p["fees"] = p.get("fees", 0.0) + fee
    if o["kind"] == "open":
        p["qty"] = side * qty
        p["entry_px"] = px
        p["t_in"] = t
        p["last_funding_ms"] = t
    else:
        pnl = p["qty"] * (px - p["entry_px"])
        st["realized"] += pnl
        p["realized"] = p.get("realized", 0.0) + pnl
        p["qty"], p["entry_px"] = 0.0, None
        fill["trade_pnl"] = pnl
    append_event({"ev": "fill", **fill})
    log(f"FILL {sym} {o['kind']} maker {qm}/{qty} ({qm / qty:.0%}) taker@{taker_px} px={px:.6g} fee={fee:.4f} "
        f"slip_vs_decision={fill['slip_vs_decision'] * 1e4:.1f} bps" + (f" TARDE {late / 60000:.0f} min" if late > 120_000 else ""))
    return fill


def apply_funding(st, t):
    for sym, p in st["pos"].items():
        if not p.get("qty"):
            continue
        ev = get("/fapi/v1/fundingRate", symbol=sym, startTime=p["last_funding_ms"] + 1, endTime=t, limit=100)
        for e in ev:
            ft, rate, mark = int(e["fundingTime"]), float(e["fundingRate"]), float(e["markPrice"] or 0)
            if ft <= p["last_funding_ms"]:
                continue
            if not mark:
                mark = float(get("/fapi/v1/premiumIndex", symbol=sym)["markPrice"])
            amt = -p["qty"] * mark * rate
            st["funding"] += amt
            p["funding"] = p.get("funding", 0.0) + amt
            p["last_funding_ms"] = ft
            append_event({"ev": "funding", "sym": sym, "t": ft, "rate": rate, "mark": mark, "amount": amt})
            log(f"FUNDING {sym} rate={rate} mark={mark} amount={amt:+.4f}")


def mark_equity(st):
    unreal, by = 0.0, {}
    for sym, p in st["pos"].items():
        u = 0.0
        if p.get("qty"):
            bt = get("/fapi/v1/ticker/bookTicker", symbol=sym)
            mid = (float(bt["bidPrice"]) + float(bt["askPrice"])) / 2
            u = p["qty"] * (mid - p["entry_px"])
        by[sym] = {"unreal": u, "realized": p.get("realized", 0.0), "fees": p.get("fees", 0.0),
                   "funding": p.get("funding", 0.0)}
        by[sym]["pnl"] = u + by[sym]["realized"] - by[sym]["fees"] + by[sym]["funding"]
        unreal += u
    eq = CAPITAL + st["realized"] + unreal - st["fees"] + st["funding"]
    return eq, by


def run_shadow(day):
    try:
        r = subprocess.run([SHADOW_PY, SHADOW_SHIM, SHADOW_SCRIPT, "--source", "api", "--day", day], cwd=SHADOW_DIR,
                           capture_output=True, text=True, timeout=600)
        return json.loads(r.stdout)
    except Exception as e:  # noqa: BLE001
        log(f"WARN sombra {day}: {e!r}")
        return None


def daily_report(st, day_ms, eq, by):
    day = dt.datetime.fromtimestamp(day_ms / 1000, dt.timezone.utc).date().isoformat()
    prev = st.get("day_snapshot") or {"eq": CAPITAL, "by": {}}
    fills = [json.loads(x) for x in open(os.path.join(VAR, "events.jsonl"))] if os.path.exists(
        os.path.join(VAR, "events.jsonl")) else []
    fills = [f for f in fills if f["ev"] == "fill" and day_ms <= f["t_fill"] < day_ms + DAY_MS]
    pnl = (eq - prev["eq"]) / CAPITAL
    sh = run_shadow(day)
    shadow = (sh or {}).get("shadow_return")
    rep = {
        "day": day, "status": STATUS, "equity": eq, "pnl_frac": pnl,
        "by_pair": {s: {"pnl_frac": (b["pnl"] - prev["by"].get(s, {}).get("pnl", 0.0)) / CAPITAL,
                        "fees": b["fees"] - prev["by"].get(s, {}).get("fees", 0.0),
                        "funding": b["funding"] - prev["by"].get(s, {}).get("funding", 0.0)} for s, b in by.items()},
        "ops": len(fills), "orders": fills,
        "fees_usdt": sum(f["fee"] for f in fills),
        "maker_fill_ratio": (sum(f["maker_qty"] * f["fill_px"] for f in fills) /
                             sum(f["qty"] * f["fill_px"] for f in fills)) if fills else None,
        "maker_fill_assumed": FILL_ASSUMED,
        "cost_per_side_vs_decision": (sum(f["slip_vs_decision"] * f["qty"] * f["fill_px"] + f["fee"] for f in fills) /
                                      sum(f["qty"] * f["fill_px"] for f in fills)) if fills else None,
        "cost_per_side_assumed": COST_RT_ASSUMED / 2,
        "target_end_of_day": {s: {"side": p["side"], "w": p["w"], "held": p["held"]} for s, p in st["pos"].items()},
        "executed_end_of_day": {s: p.get("qty", 0.0) for s, p in st["pos"].items()},
        "shadow_return": shadow, "shadow_open_positions": (sh or {}).get("open_positions_now"),
    }
    if shadow and shadow.get("portfolio") is not None:
        rep["deviation_vs_shadow"] = pnl - shadow["portfolio"]
    os.makedirs(os.path.join(VAR, "daily"), exist_ok=True)
    with open(os.path.join(VAR, "daily", f"{day}.json"), "w") as f:
        json.dump(rep, f, indent=1, default=str)
    log(f"DIA {day} pnl={pnl:+.4%} eq={eq:.2f} ops={rep['ops']} fees={rep['fees_usdt']:.2f} "
        f"maker={rep['maker_fill_ratio']} sombra={shadow and shadow.get('portfolio')} final={shadow and shadow.get('final')}")
    if pnl <= ALERT_DAY_LOSS:
        log(f"ALERTA pérdida diaria {pnl:+.2%} <= {ALERT_DAY_LOSS:+.0%}")
    st["day_snapshot"] = {"eq": eq, "by": by, "day_ms": day_ms + DAY_MS}


# ----------------------------------------------------------------------------- tick
def tick(st):
    t = now_ms()
    if st.get("killed"):
        return
    # 1) órdenes post-only vencidas
    for o in list(st["pending"]):
        if t >= o["t_place"] + POST_ONLY_WAIT_MS:
            resolve(st, o, t)
            st["pending"].remove(o)
    apply_funding(st, t)
    # 2) cierres de vela 4h nuevos
    stp = None
    for sym in PAIRS:
        bars, forming = closed_klines(sym, t)
        p = st["pos"][sym]
        new = [b for b in bars if b[0] > p["last_bar"]]
        if len(new) > 1:
            log(f"HUECO {sym}: {len(new)} velas sin procesar desde {iso(p['last_bar'])}")
        for b in new:
            i = bars.index(b)
            want, w, score, sigma = signal([x[2] for x in bars[: i + 1]])
            pos_new, act = step(p, want, w)
            log(f"SEÑAL {sym} cierre {iso(b[0] + BAR_MS)} score={score} sigma={sigma and round(sigma, 5)} "
                f"w={w and round(w, 4)} want={want} pos={p['side']}/{p['held']} -> {pos_new['side']}/{pos_new['held']} act={act}")
            append_event({"ev": "signal", "sym": sym, "bar_t": b[0], "close": b[2], "score": score, "sigma": sigma,
                          "w": w, "want": want, "act": act})
            p.update(pos_new)
            p["last_bar"] = b[0]
            if act:
                dec_bar = bars[i + 1] if i + 1 < len(bars) else (int(forming[0]), float(forming[1]), None)
                if act[0] == "close" and p.get("qty", 0) == 0 and any(o["sym"] == sym for o in st["pending"]):
                    for o in [o for o in st["pending"] if o["sym"] == sym]:
                        resolve(st, o, t)
                        st["pending"].remove(o)
                if act[0] == "close" and abs(p.get("qty", 0)) > 0:
                    place(st, sym, "close", -sign(p["qty"]), abs(p["qty"]), dec_bar[1], dec_bar[0], t)
                elif act[0] == "open":
                    stp = stp or steps()
                    qty = round_step(act[2] * CAPITAL / len(PAIRS) / dec_bar[1], stp[sym])
                    place(st, sym, "open", act[1], qty, dec_bar[1], dec_bar[0], t)
    # 3) día UTC nuevo -> reporte del anterior
    eq, by = mark_equity(st)
    snap = st.get("day_snapshot") or {}
    if snap.get("day_ms") and t >= snap["day_ms"] + DAY_MS:
        daily_report(st, snap["day_ms"], eq, by)
    st["peak"] = max(st.get("peak", CAPITAL), eq)
    if (eq - CAPITAL) / CAPITAL <= KILL_DRAWDOWN or os.path.exists(os.path.join(VAR, "KILL")):
        log(f"KILL-SWITCH eq={eq:.2f}: cierro todo (taker) y apago")
        for sym, p in st["pos"].items():
            if p.get("qty"):
                place(st, sym, "close", -sign(p["qty"]), abs(p["qty"]), None, t, t)
        for o in list(st["pending"]):
            o["t_place"] = t - POST_ONLY_WAIT_MS - 1  # sin espera: taker directo
            o["decision_px"] = o["mid_place"]
            resolve(st, o, t)
            st["pending"].remove(o)
        st["killed"] = True
    st["last_tick"] = t
    st["equity"] = eq


def init_from_shadow(path):
    """Arranque: adopta las posiciones abiertas de la sombra (lado, peso y velas en posición) y las abre ahora."""
    with open(path) as f:
        sh = json.load(f)
    t = now_ms()
    st = {"pos": {}, "pending": [], "realized": 0.0, "fees": 0.0, "funding": 0.0, "started": t,
          "day_snapshot": {"eq": CAPITAL, "by": {}, "day_ms": t - t % DAY_MS}}
    stp = steps()
    opn = sh["open_positions_now"]
    for sym in PAIRS:
        bars, forming = closed_klines(sym, t)
        o = opn.get(sym) if isinstance(opn, dict) else next((x for x in opn if x.get("symbol") == sym), None)
        st["pos"][sym] = {"side": 0, "w": 0.0, "held": 0, "qty": 0.0, "entry_px": None, "last_bar": bars[-1][0]}
        if o:
            side = int(o["side"])
            st["pos"][sym].update(side=side, w=float(o["w"]), held=int(o["bars_held"]))
            px = float(get("/fapi/v1/ticker/bookTicker", symbol=sym)["bidPrice"])
            qty = round_step(float(o["w"]) * CAPITAL / len(PAIRS) / px, stp[sym])
            place(st, sym, "open", side, qty, px, bars[-1][0] + BAR_MS, t)
            log(f"INICIO {sym} adopto de la sombra lado={side} w={o['w']} held={o['bars_held']} (entrada fuera de horario)")
    save_state(st)
    return st


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--init", help="JSON de f1_shadow.py --day (toma open_positions_now)")
    a = ap.parse_args()
    if a.init:
        init_from_shadow(a.init)
        return
    st = load_state()
    if st is None:
        log("sin state.json: arrancar con --init")
        sys.exit(1)
    try:
        tick(st)
    finally:
        save_state(st)


if __name__ == "__main__":
    main()
