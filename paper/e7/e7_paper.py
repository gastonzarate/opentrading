"""Cartera 7E V1 en paper (T-48). Un tick por barra 15m cerrada; launchd lo llama cada 60 s y no hace nada si el
corte ya se procesó.

  ~/.cache/opentrading_round4/venv/bin/python paper/e7/e7_paper.py            # tick (backend sim por defecto)
  E7_BACKEND=demo E7_DEMO_KEY=... E7_DEMO_SECRET=... ... e7_paper.py           # mismas órdenes a demo-fapi
  touch paper/e7/var/KILL                                                       # cierra todo y queda apagada

Libro por miembro (cada uno con capital/5 y su propio sizing: nocional por trade = capital/5/6 × w, w=1 salvo F1).
Las órdenes se netean por par antes de mandarse (Binance one-way), con clientOrderId `7e_<miembro>_<par>_<ts>`.
Backend sim: las órdenes que son solo de F1 (entrada/salida) van post-only al mejor precio propio apenas cierra la
vela y se resuelven a los 5 min con los aggTrades de mainnet que operaron estrictamente a través del límite
(`maker_fill_qty`, el mismo modelo que paper/f1); lo que falte se completa taker caminando el libro (depth 100).
Comisiones maker 0,02 %, taker 0,05 %. El resto de los miembros, las órdenes mixtas (F1 neteado con otro miembro) y las
salidas por riesgo van taker contra el bookTicker. Funding real de /fapi/v1/fundingRate.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
VAR = os.environ.get("E7_VAR", os.path.join(HERE, "var"))
BACKEND = os.environ.get("E7_BACKEND", "sim")
MAINNET = "https://fapi.binance.com"
DEMO = "https://demo-fapi.binance.com"
CAPITAL = 10_000.0
MEMBERS = ("F1", "E2", "E3", "D2", "M7")
N_PAIRS = 6
TAKER_FEE = 0.0005
MAKER_FEE = 0.0002
POST_ONLY_WAIT_MS = 5 * 60_000
POST_ONLY_MEMBERS = {"F1"}  # el congelado supone maker solo para F1 (T-19); el resto, taker
FILL_ASSUMED = {"F1": 0.91}  # llenado maker supuesto en la ficha de F1
COST_ASSUMED_SIDE = {"F1": 0.000375, "E2": 0.0007, "E3": 0.0007, "D2": 0.0007, "M7": 0.0007}  # cost_rt/2 congelado
# Riesgo (capa de ejecución, no parámetros de estrategia)
MEMBER_DAY_STOP = -0.02   # un miembro que pierde ≥ 2 % del capital total en el día UTC se apaga hasta el día siguiente
PORTFOLIO_DAY_STOP = -0.05  # la cartera pierde ≥ 5 % en el día → se cierra todo hasta el día siguiente
KILL_DRAWDOWN = -0.25     # equity ≤ −25 % del capital → cierra todo y queda apagada (requiere borrar var/KILLED)


def now_utc():
    return dt.datetime.now(dt.timezone.utc)


def log(msg):
    os.makedirs(VAR, exist_ok=True)
    line = f"{now_utc().isoformat(timespec='seconds')} [7E V1 {BACKEND}] {msg}"
    print(line, flush=True)
    with open(os.path.join(VAR, "e7.log"), "a") as f:
        f.write(line + "\n")


def event(ev):
    os.makedirs(VAR, exist_ok=True)
    with open(os.path.join(VAR, "events.jsonl"), "a") as f:
        f.write(json.dumps(ev, default=str) + "\n")


def get(path, base=MAINNET, **params):
    url = f"{base}{path}?{urllib.parse.urlencode(params)}"
    for i in range(5):
        try:
            with urllib.request.urlopen(url, timeout=20) as r:
                return json.load(r)
        except Exception as e:  # noqa: BLE001
            if i == 4:
                raise
            log(f"WARN http {path} {e!r}, reintento")
            time.sleep(2 * (i + 1))


# ----------------------------------------------------------------------------- estado
def new_state():
    return {"last_cut": None, "started": None, "killed": False, "realized": 0.0, "fees": 0.0, "funding": 0.0,
            "book": {m: {} for m in MEMBERS},  # book[m][pair] = {qty, entry_px, t_in, last_funding_ms}
            "member_pnl": {m: {"realized": 0.0, "fees": 0.0, "funding": 0.0} for m in MEMBERS},
            "day": None, "day_start_eq": None, "member_day_start": {}, "member_off_day": {}, "fills": [],
            "pending": []}


def load_state():
    p = os.path.join(VAR, "state.json")
    st = json.load(open(p)) if os.path.exists(p) else new_state()
    st.setdefault("pending", [])
    return st


def save_state(st):
    os.makedirs(VAR, exist_ok=True)
    tmp = os.path.join(VAR, "state.json.tmp")
    json.dump(st, open(tmp, "w"), indent=1, default=str)
    os.replace(tmp, os.path.join(VAR, "state.json"))


# ----------------------------------------------------------------------------- lógica pura (testeada)
def target_qty(targets, prices, capital=CAPITAL):
    """{(miembro, par): qty con signo}. Nocional = capital/5/6 × w."""
    out = {}
    for t in targets:
        notional = capital / len(MEMBERS) / N_PAIRS * t["w"]
        out[(t["member"], t["pair"])] = out.get((t["member"], t["pair"]), 0.0) + t["side"] * notional / prices[t["pair"]]
    return out


def diff(book, tq, off=()):
    """Deltas por miembro y par entre libro y objetivo. Miembros apagados van a 0. Un trade que sigue vivo no se
    re-dimensiona (el tamaño se fija a la entrada, como en el backtest)."""
    deltas = {}
    keys = {(m, p) for m in book for p in book[m] if book[m][p].get("qty")} | set(tq)
    for m, p in keys:
        cur = book.get(m, {}).get(p, {}).get("qty", 0.0)
        want = 0.0 if m in off else tq.get((m, p), 0.0)
        if cur and want and (cur > 0) == (want > 0):
            continue
        if want - cur:
            deltas[(m, p)] = want - cur
    return deltas


def net_by_pair(deltas):
    out = {}
    for (m, p), q in deltas.items():
        out[p] = out.get(p, 0.0) + q
    return out


def apply_fill(st, m, p, qty, px, fee, t):
    """Aplica al libro del miembro; cierra (realiza) y/o abre."""
    b = st["book"][m].setdefault(p, {"qty": 0.0, "entry_px": 0.0})
    mp = st["member_pnl"][m]
    cur = b["qty"]
    realized = 0.0
    if cur and (cur > 0) != (qty > 0):
        close = min(abs(qty), abs(cur)) * (1 if cur > 0 else -1)
        realized = close * (px - b["entry_px"])
        b["qty"] = cur - close
        qty = qty + close
        if abs(b["qty"]) < 1e-12:
            b["qty"], b["entry_px"] = 0.0, 0.0
    if qty:
        tot = b["qty"] + qty
        b["entry_px"] = (b["qty"] * b["entry_px"] + qty * px) / tot
        b["qty"] = tot
        b["t_in"] = t
        b["last_funding_ms"] = int(dt.datetime.fromisoformat(t).replace(tzinfo=dt.timezone.utc).timestamp() * 1000)
    mp["realized"] += realized
    mp["fees"] += fee
    st["realized"] += realized
    st["fees"] += fee
    return realized


def maker_fill_qty(trades, side, limit_px, qty):
    """Copia de paper/f1/f1_paper.py::maker_fill_qty (mismo modelo, sin importar el otro proceso). Post-only al mejor
    precio propio: cuenta solo lo operado estrictamente a través del límite. side +1 compra, -1 venta."""
    through = sum(q for p, q in trades if (p < limit_px if side > 0 else p > limit_px))
    return min(qty, through)


def walk_book(levels, qty):
    """Copia de paper/f1/f1_paper.py::walk_book: precio medio taker caminando el libro."""
    left, cost = qty, 0.0
    for p, q in levels:
        take = min(left, q)
        cost += take * p
        left -= take
        if left <= 1e-15:
            return cost / qty, True
    filled = qty - left
    return (cost / filled if filled > 0 else levels[0][0]), False


def use_post_only(parts, reason, backend=None):
    """Post-only solo si la orden del par es solo de miembros maker (F1), en sim o demo, y no es una salida por riesgo."""
    return (backend or BACKEND) in ("sim", "demo") and reason in ("entrada", "salida") and set(parts) <= POST_ONLY_MEMBERS


# ----------------------------------------------------------------------------- backends
def book_ticker(p):
    bt = get("/fapi/v1/ticker/bookTicker", symbol=p)
    return float(bt["bidPrice"]), float(bt["askPrice"])


def exec_sim(p, qty, cid):
    bid, ask = book_ticker(p)
    px = ask if qty > 0 else bid
    return {"px": px, "qty": qty, "fee": abs(qty) * px * TAKER_FEE, "cid": cid, "backend": "sim"}


def agg_trades(p, t0, t1):
    out, params = [], {"symbol": p, "startTime": t0, "endTime": t1, "limit": 1000}
    for _ in range(50):
        b = get("/fapi/v1/aggTrades", **params)
        out += [(float(x["p"]), float(x["q"])) for x in b if x["T"] <= t1]
        if len(b) < 1000 or b[-1]["T"] >= t1:
            break
        params = {"symbol": p, "fromId": b[-1]["a"] + 1, "limit": 1000}
    return out


def depth_side(p, side):
    book = get("/fapi/v1/depth", symbol=p, limit=100)
    return [(float(a), float(b)) for a, b in (book["asks"] if side > 0 else book["bids"])]


def place_post_only(st, p, parts, net, decision_px, t, cid, reason, t_ms=None):
    if BACKEND == "demo":
        return place_post_only_demo(st, p, parts, net, decision_px, t, cid, reason)
    bid, ask = book_ticker(p)
    side = 1 if net > 0 else -1
    o = {"pair": p, "parts": parts, "qty": net, "side": side, "limit_px": bid if side > 0 else ask,
         "mid_place": (bid + ask) / 2, "t_place_ms": t_ms or int(time.time() * 1000), "t": t,
         "decision_px": decision_px, "cid": cid, "reason": reason}
    st["pending"].append(o)
    event({"ev": "order_post_only", **o})
    log(f"ORDEN {p} qty={net:+.6f} post-only @ {o['limit_px']} cid={cid} motivo={reason} (resuelve a los 5 min)")
    return o


def resolve_post_only(st, o, now_ms, trades_fn=None, depth_fn=None):
    """Resuelve una orden post-only: maker lo que operó a través del límite en [t_place, t_place+5 min], resto taker."""
    if o.get("backend") == "demo":
        return resolve_post_only_demo(st, o, now_ms)
    trades_fn, depth_fn = trades_fn or agg_trades, depth_fn or depth_side
    p, side, q = o["pair"], o["side"], abs(o["qty"])
    tr = trades_fn(p, o["t_place_ms"], o["t_place_ms"] + POST_ONLY_WAIT_MS)
    qm = round(maker_fill_qty(tr, side, o["limit_px"], q), 12)
    rest = q - qm
    taker_px = walk_book(depth_fn(p, side), rest)[0] if rest > 1e-12 else None
    px = (qm * o["limit_px"] + rest * (taker_px or 0.0)) / q
    fee = qm * o["limit_px"] * MAKER_FEE + rest * (taker_px or 0.0) * TAKER_FEE
    late = now_ms - (o["t_place_ms"] + POST_ONLY_WAIT_MS)
    fill = {"px": px, "qty": o["qty"], "fee": fee, "cid": o["cid"], "backend": "sim_post_only",
            "maker_qty": qm, "taker_qty": rest, "taker_px": taker_px, "maker_ratio": qm / q,
            "slip_vs_mid": side * (px / o["mid_place"] - 1), "late_ms": late}
    log(f"FILL post-only {p} maker {qm:.6g}/{q:.6g} ({qm / q:.0%}) taker@{taker_px} px={px:.6g} fee={fee:.4f}"
        + (f" TARDE {late / 60000:.0f} min (el resto taker usa el libro de ahora)" if late > 120_000 else ""))
    allocate(st, p, o["parts"], fill, {p: o["decision_px"]}, o["t"], o["reason"])
    return fill


def resolve_due(st, now_ms, **kw):
    """Resuelve las post-only vencidas. Devuelve cuántas siguen pendientes."""
    for o in list(st["pending"]):
        if now_ms >= o["t_place_ms"] + POST_ONLY_WAIT_MS:
            resolve_post_only(st, o, now_ms, **kw)
            st["pending"].remove(o)
    return len(st["pending"])


class DemoError(Exception):
    def __init__(self, code, msg):
        super().__init__(f"{code} {msg}")
        self.code, self.msg = code, msg


def demo_req(method, path, **params):
    """Request firmado a demo-fapi. Devuelve el JSON; un error de Binance (HTTP 4xx con code) levanta DemoError.
    Solo reintenta GET/DELETE ante fallas de red: un POST de orden no se reintenta a ciegas (podría duplicarla)."""
    key, sec = os.environ["E7_DEMO_KEY"], os.environ["E7_DEMO_SECRET"]
    for i in range(3 if method != "POST" else 1):
        params["timestamp"] = int(time.time() * 1000)
        qs = urllib.parse.urlencode(params)
        sig = hmac.new(sec.encode(), qs.encode(), hashlib.sha256).hexdigest()
        req = urllib.request.Request(f"{DEMO}{path}?{qs}&signature={sig}", method=method, headers={"X-MBX-APIKEY": key})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            try:
                b = json.loads(e.read().decode())
            except Exception:  # noqa: BLE001
                b = {"code": e.code, "msg": str(e)}
            raise DemoError(b.get("code"), b.get("msg")) from None
        except Exception as e:  # noqa: BLE001
            if method == "POST" or i == 2:
                raise
            log(f"WARN demo {method} {path} {e!r}, reintento")
            time.sleep(2 * (i + 1))


_FILTERS = {}


def demo_filters(p):
    """(stepSize, tickSize) del par en demo-fapi, cacheado por proceso."""
    if p not in _FILTERS:
        info = get("/fapi/v1/exchangeInfo", base=DEMO)
        for s in info["symbols"]:
            f = {x["filterType"]: x for x in s["filters"]}
            _FILTERS[s["symbol"]] = (float(f["LOT_SIZE"]["stepSize"]), float(f["PRICE_FILTER"]["tickSize"]))
    return _FILTERS[p]


def fmt(x):
    return f"{x:.8f}".rstrip("0").rstrip(".")


def round_step(q, step):
    return round(round(abs(q) / step) * step, 12)


def exec_demo(p, qty, cid):
    step, _ = demo_filters(p)
    q = round_step(qty, step)
    r = demo_req("POST", "/fapi/v1/order", symbol=p, side="BUY" if qty > 0 else "SELL", type="MARKET",
                 quantity=fmt(q), newClientOrderId=cid[:36], newOrderRespType="RESULT")
    px = float(r["avgPrice"])
    filled = float(r["executedQty"]) * (1 if qty > 0 else -1)
    return {"px": px, "qty": filled, "fee": abs(filled) * px * TAKER_FEE, "cid": cid, "backend": "demo", "orderId": r["orderId"]}


def place_post_only_demo(st, p, parts, net, decision_px, t, cid, reason):
    """LIMIT GTX (post-only) al bid si compra o al ask si vende, sobre el libro de demo-fapi, con el cid 7e_. Si Binance
    la rechaza porque cruzaría (-5022) o la expira al entrar, todo va MARKET ya (maker 0 %)."""
    step, _ = demo_filters(p)
    bt = get("/fapi/v1/ticker/bookTicker", base=DEMO, symbol=p)
    side = 1 if net > 0 else -1
    px_s = bt["bidPrice"] if side > 0 else bt["askPrice"]  # string del exchange: ya está en tickSize
    q = round_step(net, step)
    o = {"pair": p, "parts": parts, "qty": net, "qty_sent": q, "side": side, "limit_px": float(px_s),
         "mid_place": (float(bt["bidPrice"]) + float(bt["askPrice"])) / 2, "t_place_ms": int(time.time() * 1000),
         "t": t, "decision_px": decision_px, "cid": cid[:36], "reason": reason, "backend": "demo"}
    try:
        r = demo_req("POST", "/fapi/v1/order", symbol=p, side="BUY" if side > 0 else "SELL", type="LIMIT",
                     timeInForce="GTX", quantity=fmt(q), price=px_s, newClientOrderId=o["cid"], newOrderRespType="RESULT")
        o["orderId"], status = r["orderId"], r.get("status")
    except DemoError as e:
        if e.code != -5022:
            raise
        status = "REJECTED_5022"
    event({"ev": "order_post_only", **o, "status": status})
    if status in ("EXPIRED", "REJECTED", "REJECTED_5022"):
        log(f"ORDEN {p} post-only {status} (cruzaba) cid={o['cid']}: todo MARKET")
        finish_demo(st, o, 0.0, 0.0, int(time.time() * 1000))
        return o
    st["pending"].append(o)
    log(f"ORDEN {p} qty={net:+.6f} post-only GTX @ {px_s} cid={o['cid']} orderId={o['orderId']} motivo={reason} "
        f"(consulta/cancela a los 5 min)")
    return o


def resolve_post_only_demo(st, o, now_ms):
    """A los 5 min: consulta la orden; si no se llenó del todo la cancela (si ya no existe, vuelve a consultar) y manda
    el resto MARKET. Maker = executedQty de la LIMIT al avgPrice que reporta Binance."""
    p = o["pair"]
    r = demo_req("GET", "/fapi/v1/order", symbol=p, origClientOrderId=o["cid"])
    if r["status"] not in ("FILLED", "CANCELED", "EXPIRED"):
        try:
            r = demo_req("DELETE", "/fapi/v1/order", symbol=p, origClientOrderId=o["cid"])
        except DemoError as e:
            if e.code != -2011:  # -2011: ya no está abierta (se llenó entre la consulta y la cancelación)
                raise
            r = demo_req("GET", "/fapi/v1/order", symbol=p, origClientOrderId=o["cid"])
        if r["status"] not in ("FILLED", "CANCELED", "EXPIRED"):  # la respuesta del cancel puede venir sin actualizar
            r = demo_req("GET", "/fapi/v1/order", symbol=p, origClientOrderId=o["cid"])
    qm = float(r.get("executedQty") or 0.0)
    pm = float(r.get("avgPrice") or 0.0) if qm else 0.0
    return finish_demo(st, o, qm, pm, now_ms, status=r["status"])


def finish_demo(st, o, qm, pm, now_ms, status=None):
    """Completa MARKET lo que faltó de la post-only demo y reparte el fill combinado entre los miembros."""
    p, side = o["pair"], o["side"]
    step, _ = demo_filters(p)
    q = o.get("qty_sent") or round_step(o["qty"], step)
    rest = round_step(q - qm, step) if q - qm > step / 2 else 0.0
    tk = exec_demo(p, side * rest, o["cid"][:34] + "_m") if rest else None
    taker_px = tk["px"] if tk else None
    tq = abs(tk["qty"]) if tk else 0.0
    done = qm + tq
    px = (qm * pm + tq * (taker_px or 0.0)) / done if done else o["limit_px"]
    fee = qm * pm * MAKER_FEE + tq * (taker_px or 0.0) * TAKER_FEE
    late = max(0, now_ms - (o["t_place_ms"] + POST_ONLY_WAIT_MS))
    fill = {"px": px, "qty": side * done, "fee": fee, "cid": o["cid"], "backend": "demo_post_only",
            "maker_qty": qm, "taker_qty": tq, "taker_px": taker_px, "maker_ratio": qm / done if done else 0.0,
            "slip_vs_mid": side * (px / o["mid_place"] - 1), "late_ms": late, "status": status}
    log(f"FILL post-only demo {p} {status} maker {qm:.6g}@{pm:.6g} taker {tq:.6g}@{taker_px} px={px:.6g} fee={fee:.4f}")
    allocate(st, p, o["parts"], fill, {p: o["decision_px"]}, o["t"], o["reason"])
    return fill


def allocate(st, p, parts, fill, decision_px, t, reason):
    """Reparte un fill (o un neteo interno) entre los miembros a prorrata y lo registra."""
    gross = sum(abs(q) for q in parts.values()) or 1.0
    for m, q in parts.items():
        fee = fill["fee"] * abs(q) / gross if fill["qty"] else 0.0
        slip = (fill["px"] / decision_px[p] - 1) * (1 if q > 0 else -1)
        rz = apply_fill(st, m, p, q, fill["px"], fee, t)
        rec = {"ev": "fill", "t": t, "member": m, "pair": p, "qty": q, "px": fill["px"], "decision_px": decision_px[p],
               "slippage": slip, "fee": fee, "realized": rz, "cid": fill["cid"], "backend": fill["backend"], "reason": reason}
        if "maker_ratio" in fill:
            rec.update({k: fill[k] for k in ("maker_ratio", "slip_vs_mid", "late_ms")})
        st["fills"].append(rec)
        event(rec)
        log(f"FILL {m} {p} qty={q:+.6f} px={fill['px']} decision={decision_px[p]} slip={slip*1e4:+.2f}bp fee={fee:.4f}")


def execute(st, deltas, decision_px, t, reason):
    """Netea por par, manda una orden por par y reparte el fill entre miembros a prorrata. En sim, las órdenes que son
    solo de F1 quedan post-only pendientes (ver resolve_due)."""
    ex = exec_demo if BACKEND == "demo" else exec_sim
    ts = t.replace("-", "").replace(":", "").replace(" ", "T")[:13]
    for p, net in net_by_pair(deltas).items():
        parts = {m: q for (m, pp), q in deltas.items() if pp == p}
        if abs(net) < 1e-12:  # se cruzan entre miembros: sin orden, se transfiere al precio de decisión
            fill = {"px": decision_px[p], "qty": 0.0, "fee": 0.0, "cid": "interno", "backend": "neteo"}
        else:
            cid = f"7e_{'+'.join(sorted(parts))}_{p[:-4]}_{ts}"
            if use_post_only(parts, reason):
                place_post_only(st, p, parts, net, decision_px[p], t, cid, reason)
                continue
            log(f"ORDEN {p} qty={net:+.6f} cid={cid} motivo={reason}")
            fill = ex(p, net, cid)
        allocate(st, p, parts, fill, decision_px, t, reason)


def apply_funding(st, now_ms):
    for m in MEMBERS:
        for p, b in st["book"][m].items():
            if not b.get("qty"):
                continue
            for e in get("/fapi/v1/fundingRate", symbol=p, startTime=b["last_funding_ms"] + 1, endTime=now_ms, limit=100):
                ft, rate = int(e["fundingTime"]), float(e["fundingRate"])
                mark = float(e.get("markPrice") or 0) or float(get("/fapi/v1/premiumIndex", symbol=p)["markPrice"])
                amt = -b["qty"] * mark * rate
                st["funding"] += amt
                st["member_pnl"][m]["funding"] += amt
                b["last_funding_ms"] = ft
                event({"ev": "funding", "member": m, "pair": p, "t": ft, "rate": rate, "mark": mark, "amount": amt})
                log(f"FUNDING {m} {p} rate={rate} amount={amt:+.4f}")


def equity(st, prices):
    by = {}
    for m in MEMBERS:
        u = sum(b["qty"] * (prices[p] - b["entry_px"]) for p, b in st["book"][m].items() if b.get("qty"))
        mp = st["member_pnl"][m]
        by[m] = u + mp["realized"] - mp["fees"] + mp["funding"]
    return CAPITAL + sum(by.values()), by


# ----------------------------------------------------------------------------- reporte diario
def read_shadow(day):
    path = os.path.expanduser("~/.cache/opentrading_round4/wt/research/round4_hf/forward/7E_V1_daily.csv")
    if not os.path.exists(path):
        return None
    import csv
    rows = [r for r in csv.DictReader(open(path)) if r["date"] == day]
    return rows[-1] if rows else None


def maker_ratio_weighted(fills):
    """Llenado maker real ponderado por nocional sobre los fills post-only; None si no hubo."""
    po = [f for f in fills if "maker_ratio" in f]
    den = sum(abs(f["qty"]) * f["px"] for f in po)
    return sum(f["maker_ratio"] * abs(f["qty"]) * f["px"] for f in po) / den if den else None


def exec_cost(fills):
    """Costo de ejecución real de órdenes: excluye adopciones (toman la posición viva al precio actual, no son una
    orden de la estrategia) y separa post-only de taker. Slippage medio simple contra el precio de decisión
    (open de la barra, el del backtest; positivo = en contra) y comisión ponderada por nocional, en bp."""
    def agg(fs):
        n = sum(abs(f["qty"]) * f["px"] for f in fs)
        return {"n": len(fs), "slippage_bp": sum(f["slippage"] for f in fs) / len(fs) * 1e4 if fs else None,
                "fee_bp": sum(f["fee"] for f in fs) / n * 1e4 if n else None}
    ex = [f for f in fills if f["reason"] != "adopcion"]
    return {"todas": agg(ex), "post_only": agg([f for f in ex if "maker_ratio" in f]),
            "taker": agg([f for f in ex if "maker_ratio" not in f]), "adopciones": len(fills) - len(ex)}


def daily_report(st, day, eq, by):
    fills = [f for f in st["fills"] if f["t"][:10] == day]
    pnl = {m: by[m] - st["member_day_start"].get(m, 0.0) for m in MEMBERS}
    rep = {"date": day, "backend": BACKEND, "equity_end": eq, "pnl_usdt": eq - st["day_start_eq"],
           "pnl_frac": (eq - st["day_start_eq"]) / CAPITAL,
           "pnl_member_frac": {m: pnl[m] / CAPITAL * len(MEMBERS) for m in MEMBERS},  # fracción del capital del miembro
           "ops": {m: sum(1 for f in fills if f["member"] == m and f["reason"] == "entrada") for m in MEMBERS},
           "fees": sum(f["fee"] for f in fills),
           "slippage_bp_real": {m: (sum(f["slippage"] for f in fills if f["member"] == m) /
                                    max(1, sum(1 for f in fills if f["member"] == m)) * 1e4) for m in MEMBERS},
           "cost_side_bp_assumed": {m: COST_ASSUMED_SIDE[m] * 1e4 for m in MEMBERS},
           "fee_bp_real": {m: (sum(f["fee"] for f in fills if f["member"] == m) /
                               (sum(abs(f["qty"]) * f["px"] for f in fills if f["member"] == m) or 1.0) * 1e4) for m in MEMBERS},
           "exec_cost": {m: exec_cost([f for f in fills if f["member"] == m]) for m in MEMBERS},
           "maker_fill_real": {m: maker_ratio_weighted([f for f in fills if f["member"] == m]) for m in POST_ONLY_MEMBERS},
           "maker_fill_assumed": FILL_ASSUMED,
           "positions_end": {m: {p: b for p, b in st["book"][m].items() if b.get("qty")} for m in MEMBERS}}
    sh = read_shadow(day)
    if sh:
        rep["shadow"] = {k: float(sh[f"pnl_{k}"]) for k in (*MEMBERS, "V1")}
        rep["desvio_V1"] = rep["pnl_frac"] - rep["shadow"]["V1"]
        rep["desvio_member"] = {m: rep["pnl_member_frac"][m] / len(MEMBERS) - rep["shadow"][m] / len(MEMBERS) for m in MEMBERS}
    else:
        rep["shadow"] = "pendiente (la sombra de @quant corre D+1 después de 00:15 UTC; regenerar con --report DIA)"
    d = os.path.join(VAR, "daily")
    os.makedirs(d, exist_ok=True)
    json.dump(rep, open(os.path.join(d, f"{day}.json"), "w"), indent=1, default=str)
    log(f"DIA {day} pnl={rep['pnl_frac']*100:+.3f}% fees={rep['fees']:.2f} ops={rep['ops']} sombra={'sí' if sh else 'pendiente'}")
    return rep


# ----------------------------------------------------------------------------- tick
def tick(force=False):
    import pandas as pd
    import signals as S
    st = load_state()
    cut = pd.Timestamp.now("UTC").tz_localize(None).floor("15min")
    if st["killed"]:
        return
    if st["pending"]:
        left = resolve_due(st, int(time.time() * 1000))
        save_state(st)
        if left:
            return  # una post-only sigue abierta: no decidir encima de ella
    if st["last_cut"] == str(cut) and not force:
        return
    if pd.Timestamp.now("UTC").tz_localize(None) < cut + pd.Timedelta("20s"):
        return  # dejar que Binance cierre la barra
    t = str(cut)
    prices = {p: float(get("/fapi/v1/klines", symbol=p, interval="15m", startTime=int(cut.tz_localize("UTC").timestamp() * 1000), limit=1)[0][1])
              for p in S.L.PAIRS}  # open de la barra en curso = precio de decisión del backtest
    now_ms = int(time.time() * 1000)
    if st["started"]:
        apply_funding(st, now_ms)
    eq, by = equity(st, prices)
    day = t[:10]
    if st["day"] != day:
        if st["day"]:
            daily_report(st, st["day"], eq, by)
        st["day"], st["day_start_eq"], st["member_day_start"], st["member_off_day"] = day, eq, dict(by), {}
    # riesgo
    killed = os.path.exists(os.path.join(VAR, "KILL")) or (eq - CAPITAL) / CAPITAL <= KILL_DRAWDOWN
    off = set(MEMBERS) if (eq - st["day_start_eq"]) / CAPITAL <= PORTFOLIO_DAY_STOP else set()
    for m in MEMBERS:
        if (by[m] - st["member_day_start"].get(m, 0.0)) / CAPITAL <= MEMBER_DAY_STOP:
            if not st["member_off_day"].get(m):
                log(f"STOP DIARIO {m}: pierde {(by[m]-st['member_day_start'].get(m,0))/CAPITAL*100:.2f}% del capital hoy")
            st["member_off_day"][m] = True
    off |= {m for m, v in st["member_off_day"].items() if v}
    if killed:
        off = set(MEMBERS)
        for o in list(st["pending"]):  # no debería haber (tick espera), pero si las hay se resuelven ya
            resolve_post_only(st, o, now_ms)
            st["pending"].remove(o)
        log(f"KILL: equity={eq:.2f} → cierra todo y queda apagada")
    # señales
    t0 = time.time()
    X = S.fetch(cut, prices)
    tg = S.targets(S.run_members(X), cut)
    for x in tg:
        log(f"SEÑAL {x['member']} {x['pair']} lado={x['side']:+d} w={x['w']:.4f} t_in={x['t_in']}{' NUEVA' if x['new'] else ''}")
    event({"ev": "targets", "t": t, "targets": tg, "secs": round(time.time() - t0, 1), "forward_sha": S.forward_sha()[:12]})
    tq = target_qty(tg, prices)
    deltas = diff(st["book"], tq, off)
    first = st["started"] is None
    reason = "adopcion" if first else "entrada"
    entries = {k: v for k, v in deltas.items() if tq.get(k)}
    exits = {k: v for k, v in deltas.items() if not tq.get(k) or k[0] in off}
    if exits:
        execute(st, exits, prices, t, "salida" if not off else "riesgo")
    if entries and not killed:
        execute(st, {k: v for k, v in entries.items() if k[0] not in off}, prices, t, reason)
    if first:
        st["started"] = t
    st["last_cut"] = t
    st["killed"] = killed
    eq, by = equity(st, prices)
    log(f"TICK {t} objetivo={len(tg)} deltas={len(deltas)} equity={eq:.2f} " + " ".join(f"{m}={by[m]:+.2f}" for m in MEMBERS))
    save_state(st)


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", help="regenerar el reporte de un día (AAAA-MM-DD) con la sombra ya publicada")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    if a.report:
        st = load_state()
        rp = os.path.join(VAR, "daily", f"{a.report}.json")
        rep = json.load(open(rp))
        fills = [f for f in st["fills"] if f["t"][:10] == a.report]
        rep["exec_cost"] = {m: exec_cost([f for f in fills if f["member"] == m]) for m in MEMBERS}
        sh = read_shadow(a.report)
        json.dump(rep, open(rp, "w"), indent=1, default=str)
        if sh:
            rep["shadow"] = {k: float(sh[f"pnl_{k}"]) for k in (*MEMBERS, "V1")}
            rep["desvio_V1"] = rep["pnl_frac"] - rep["shadow"]["V1"]
            json.dump(rep, open(rp, "w"), indent=1, default=str)
        print(json.dumps(rep, indent=1, default=str))
        return
    lock = os.path.join(VAR, "tick.lock")
    os.makedirs(VAR, exist_ok=True)
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL)
    except FileExistsError:
        if time.time() - os.path.getmtime(lock) < 600:
            return
        os.remove(lock)
        fd = os.open(lock, os.O_CREAT | os.O_EXCL)
    try:
        tick(a.force)
    except Exception as e:  # noqa: BLE001
        log(f"ERROR tick: {e!r}")
        raise
    finally:
        os.close(fd)
        os.remove(lock)


if __name__ == "__main__":
    main()
