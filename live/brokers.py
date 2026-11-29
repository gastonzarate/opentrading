"""Brokers del modo live: Binance Futures USDT-M (testnet/demo o real) y uno simulado para tests.

Interfaz común:
  meta(sym)            -> {"step": float, "min_notional": float}
  mid(sym)             -> float (mid del libro)
  positions()          -> {sym: qty firmada} (solo != 0)
  set_leverage(sym, n)
  market(sym, qty, reduce_only) -> {"qty": firmada, "avg": precio, "fee": USDT}
  funding_since(ms)    -> {sym: USDT cobrado(+)/pagado(-)}

Solo stdlib (urllib), igual que el paper de X7. Las claves se leen de variables de entorno cuyo nombre va en la
configuración; nunca se escriben en logs.
"""
import hashlib
import hmac
import json
import math
import os
import time
import urllib.error
import urllib.parse
import urllib.request

MAINNET = "https://fapi.binance.com"
TESTNET = "https://demo-fapi.binance.com"  # la "testnet" actual de Binance Futures (dinero ficticio)


class BrokerError(RuntimeError):
    pass


class BinanceFutures:
    def __init__(self, base, key, secret, recv_window=5000):
        if not key or not secret:
            raise BrokerError("faltan claves (ver key_env/secret_env en la configuración)")
        self.base, self.key, self.secret, self.recv = base.rstrip("/"), key, secret, recv_window
        self._meta = None

    # ------------------------------------------------------------------ http
    def _req(self, method, path, signed=False, **params):
        params = {k: v for k, v in params.items() if v is not None}
        if signed:
            params["timestamp"] = int(time.time() * 1000)
            params["recvWindow"] = self.recv
            q = urllib.parse.urlencode(params)
            params_q = q + "&signature=" + hmac.new(self.secret.encode(), q.encode(), hashlib.sha256).hexdigest()
        else:
            params_q = urllib.parse.urlencode(params)
        url = f"{self.base}{path}"
        data = None
        if method == "GET" or method == "DELETE":
            url += "?" + params_q if params_q else ""
        else:
            data = params_q.encode()
        r = urllib.request.Request(url, data=data, method=method, headers={"X-MBX-APIKEY": self.key})
        for attempt in range(3):
            try:
                with urllib.request.urlopen(r, timeout=20) as resp:
                    return json.loads(resp.read())
            except urllib.error.HTTPError as e:
                body = e.read().decode(errors="replace")[:300]
                if e.code in (418, 429) or e.code >= 500:
                    time.sleep(2 * (attempt + 1))
                    continue
                raise BrokerError(f"{method} {path} -> {e.code} {body}") from None
            except urllib.error.URLError:
                time.sleep(2 * (attempt + 1))
        raise BrokerError(f"{method} {path}: sin respuesta tras 3 intentos")

    # ------------------------------------------------------------------ interfaz
    def meta(self, sym):
        if self._meta is None:
            info = self._req("GET", "/fapi/v1/exchangeInfo")
            self._meta = {}
            for x in info["symbols"]:
                f = {k["filterType"]: k for k in x["filters"]}
                step = float((f.get("MARKET_LOT_SIZE") or f["LOT_SIZE"])["stepSize"])
                lot = float(f["LOT_SIZE"]["stepSize"])
                self._meta[x["symbol"]] = {"step": max(step, lot), "status": x["status"],
                                           "min_notional": float(f.get("MIN_NOTIONAL", {}).get("notional", 5))}
        if sym not in self._meta:
            raise BrokerError(f"{sym} no existe en este exchange")
        return self._meta[sym]

    def mid(self, sym):
        bt = self._req("GET", "/fapi/v1/ticker/bookTicker", symbol=sym)
        return (float(bt["bidPrice"]) + float(bt["askPrice"])) / 2

    def positions(self):
        out = {}
        for p in self._req("GET", "/fapi/v2/positionRisk", signed=True):
            q = float(p["positionAmt"])
            if q:
                out[p["symbol"]] = q
        return out

    def position_mode_one_way(self):
        return not self._req("GET", "/fapi/v1/positionSide/dual", signed=True)["dualSidePosition"]

    def set_leverage(self, sym, n):
        self._req("POST", "/fapi/v1/leverage", signed=True, symbol=sym, leverage=int(n))

    def market(self, sym, qty, reduce_only=False):
        side = "BUY" if qty > 0 else "SELL"
        o = self._req("POST", "/fapi/v1/order", signed=True, symbol=sym, side=side, type="MARKET",
                      quantity=_fmt(abs(qty), self.meta(sym)["step"]),
                      reduceOnly="true" if reduce_only else None, newOrderRespType="RESULT")
        oid = o["orderId"]
        for _ in range(10):  # la orden de mercado se llena al instante; RESULT ya trae avgPrice/executedQty
            if o.get("status") == "FILLED":
                break
            time.sleep(0.5)
            o = self._req("GET", "/fapi/v1/order", signed=True, symbol=sym, orderId=oid)
        if "avgPrice" not in o or not float(o.get("executedQty") or 0):  # la demo a veces responde sin avgPrice
            o = self._req("GET", "/fapi/v1/order", signed=True, symbol=sym, orderId=oid)
        filled = float(o["executedQty"])
        if o.get("status") != "FILLED" or not filled:
            raise BrokerError(f"orden {sym} {side} {qty} no se llenó: {o.get('status')}")
        fee = 0.0
        for _ in range(5):
            trades = self._req("GET", "/fapi/v1/userTrades", signed=True, symbol=sym, orderId=oid)
            if trades:
                fee = sum(float(t["commission"]) for t in trades if t.get("commissionAsset") == "USDT")
                break
            time.sleep(0.5)
        return {"qty": filled if qty > 0 else -filled, "avg": float(o["avgPrice"]), "fee": fee, "order_id": oid}

    def funding_since(self, since_ms):
        out = {}
        rows = self._req("GET", "/fapi/v1/income", signed=True, incomeType="FUNDING_FEE", startTime=since_ms + 1,
                         limit=1000)
        for r in rows:
            out[r["symbol"]] = out.get(r["symbol"], 0.0) + float(r["income"])
        return out


def _fmt(q, step):
    dec = max(0, -int(math.floor(math.log10(step)))) if step < 1 else 0
    return f"{q:.{dec}f}"


class SimBroker:
    """Exchange en memoria para tests: precios fijados a mano, fill al mid ± slip, comisión taker."""

    def __init__(self, prices, fee=0.0005, slip=0.0002, step=0.001, min_notional=5.0):
        self.px = dict(prices)
        self.fee, self.slip, self.step, self.min_notional = fee, slip, step, min_notional
        self.pos, self.lev, self.orders, self.funding = {}, {}, [], {}
        self.fail_on = set()
        self.down = False  # True: el exchange no responde (para C3d)

    def meta(self, sym):
        return {"step": self.step, "min_notional": self.min_notional}

    def mid(self, sym):
        if self.down:
            raise BrokerError("simulado: exchange caído")
        return self.px[sym]

    def positions(self):
        if self.down:
            raise BrokerError("simulado: exchange caído")
        return {s: q for s, q in self.pos.items() if abs(q) > 1e-12}

    def set_leverage(self, sym, n):
        self.lev[sym] = n

    def market(self, sym, qty, reduce_only=False):
        if sym in self.fail_on:
            raise BrokerError(f"simulado: {sym} rechazada")
        if reduce_only:
            cur = self.pos.get(sym, 0.0)
            if cur * qty >= 0 or abs(qty) > abs(cur) + 1e-12:
                raise BrokerError("reduceOnly inválida")
        avg = self.px[sym] * (1 + self.slip * (1 if qty > 0 else -1))
        self.pos[sym] = self.pos.get(sym, 0.0) + qty
        fee = abs(qty) * avg * self.fee
        self.orders.append((sym, qty, avg, reduce_only))
        return {"qty": qty, "avg": avg, "fee": fee, "order_id": len(self.orders)}

    def funding_since(self, since_ms):
        out, self.funding = self.funding, {}
        return out
