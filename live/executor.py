"""Modo live del ejecutor: lleva pesos objetivo de una estrategia a Binance Futures con límites de riesgo duros.

Uso (ver live/README.md):
  python3 -m live.executor --config live/configs/<estrategia>.json tick          # chequeo de límites (cada 15 min)
  python3 -m live.executor --config ... tick --rebalance                          # + rebalanceo del día
  python3 -m live.executor --config ... kill                                      # KILL manual: cierra todo y apaga
  python3 -m live.executor --config ... status | reconcile

La estrategia solo entrega pesos objetivo (fracción del equity asignado, + long / - short). Pasar una estrategia de
paper a live es cambiar la configuración: `mode`, `base_url`, claves y límites. La lógica de la señal no se toca.

Límites (todos en la configuración, por estrategia):
  capital_usd          capital asignado fijo; el equity se mide sobre esto, no sobre el wallet.
  max_leverage         nocional bruto <= capital * max_leverage (se escalan los pesos); también se fija en el exchange.
  max_order_usd        tamaño máximo por orden; las órdenes más grandes se parten.
  max_drawdown_pct     C1: corte si el drawdown pico a valle del equity <= -X. @validacion: 1,5x |maxDD| del backtest.
  max_daily_loss_pct   C2: corte si equity/equity_inicio_del_día_UTC - 1 <= -X.
  pilot_limits         {"file": "research/validation/pilot_limits.json", "id": "E6"}: toma C1/C2 (gana el más
                       estricto contra la config) y sr_p_daily de la entrada de la estrategia (CRITERIO v2.2 §7).
  shadow_csv           CSV de la sombra (date,pnl_shadow,ops_shadow) para C3b/C3c. sr_p_daily: Sharpe diario para C4.
Cortes C3a (slippage), C3b (PnL vs sombra), C3c (ops vs sombra), C3d (estado sin confirmar), C4 (futilidad) en
live/pilot_cuts.py; C5 (tope del piloto entero) en live/pilot.py.
Corte = cierra todas las posiciones de la estrategia con reduceOnly, escribe var/KILLED y no vuelve a operar hasta
`rearm` (que solo hace una persona).
"""
import argparse
import datetime as dt
import importlib
import json
import math
import os
import sys

from live import pilot_cuts as pc
from live.brokers import MAINNET, TESTNET, BinanceFutures, BrokerError

DAY_MS = 86_400_000
DEFAULTS = {
    "mode": "live", "base_url": TESTNET, "key_env": "BINANCE_DEMO_API_KEY", "secret_env": "BINANCE_DEMO_API_SECRET",
    "capital_usd": 500.0, "max_leverage": 2.0, "max_order_usd": 250.0, "max_drawdown_pct": None,
    "max_daily_loss_pct": None, "reconcile_tol_pct": 0.02, "allow_mainnet": False, "slippage_assumed_pct": 0.07,
    "symbols": None, "strategy": None, "strategy_args": {},
    "pilot_limits": None, "shadow_csv": None, "sr_p_daily": None,
}


def _read_json(p):
    with open(p) as f:
        return json.load(f)


class ConfigError(ValueError):
    pass


def load_config(path):
    cfg = dict(DEFAULTS)
    cfg.update(_read_json(path))
    cfg["_path"] = os.path.abspath(path)
    cfg.setdefault("var_dir", os.path.join(os.path.dirname(cfg["_path"]), "..", "var", cfg.get("name", "x")))
    try:
        pc.apply_limits(cfg)
    except (pc.LimitsError, OSError) as e:
        raise ConfigError(str(e)) from e
    validate(cfg)
    return cfg


def validate(cfg):
    if not cfg.get("name"):
        raise ConfigError("falta name")
    for k in ("max_drawdown_pct", "max_daily_loss_pct"):
        v = cfg.get(k)
        if v is None or not (0 < v < 1):
            raise ConfigError(f"{k} es obligatorio y va en (0, 1): lo fija @validacion por estrategia")
    if not (0 < cfg["capital_usd"]) or not (0 < cfg["max_leverage"] <= 5) or not (0 < cfg["max_order_usd"]):
        raise ConfigError("capital_usd, max_leverage (<=5) y max_order_usd deben ser > 0")
    if cfg["base_url"].rstrip("/") == MAINNET:
        armed = os.environ.get("OPENTRADING_LIVE_ARMED")
        if not cfg["allow_mainnet"] or armed != cfg["name"]:
            raise ConfigError("mainnet bloqueado: requiere allow_mainnet=true en la configuración y "
                              f"OPENTRADING_LIVE_ARMED={cfg['name']} en el entorno (puesta en real aprobada)")
        missing = [k for k in ("pilot_limits", "shadow_csv", "sr_p_daily") if cfg.get(k) in (None, "")]
        if missing:
            raise ConfigError(f"mainnet requiere {missing}: sin ellos no se pueden aplicar C1-C4 de CRITERIO §7.2")
    elif cfg["base_url"].rstrip("/") != TESTNET:
        raise ConfigError(f"base_url desconocida: {cfg['base_url']}")


def make_broker(cfg):
    return BinanceFutures(cfg["base_url"], os.environ.get(cfg["key_env"]), os.environ.get(cfg["secret_env"]))


def load_strategy(cfg):
    """`strategy` = "modulo:funcion"; la función recibe (now_utc, **strategy_args) y devuelve {símbolo: peso}."""
    mod, fn = cfg["strategy"].split(":")
    return getattr(importlib.import_module(mod), fn)


def fixed_weights(now, weights=None, **_):
    """Estrategia de prueba: pesos fijos de la configuración (para la prueba de punta a punta en testnet)."""
    return dict(weights or {})


class Executor:
    def __init__(self, cfg, broker, now_fn=None):
        self.cfg, self.b = cfg, broker
        self.now_fn = now_fn or (lambda: dt.datetime.now(dt.timezone.utc))
        self.var = cfg["var_dir"]
        os.makedirs(os.path.join(self.var, "daily"), exist_ok=True)

    # ------------------------------------------------------------------ estado y log
    def path(self, *p):
        return os.path.join(self.var, *p)

    def log(self, msg):
        line = f"{self.now_fn().isoformat(timespec='seconds')} [{self.cfg['name']}|{self.cfg['mode']}] {msg}"
        print(line, flush=True)
        with open(self.path("live.log"), "a") as f:
            f.write(line + "\n")

    def load(self):
        p = self.path("state.json")
        if os.path.exists(p):
            with open(p) as f:
                st = json.load(f)
            for k, v in (("days", {}), ("today_ops", 0), ("slips_bps", []), ("unconfirmed", 0),
                         ("mismatch_rebalances", 0), ("cut_code", None)):
                st.setdefault(k, v)
            return st
        c = float(self.cfg["capital_usd"])
        return {"capital": c, "cash": c, "pos": {}, "day": None, "day_start_equity": c, "peak": c,
                "last_funding_ms": int(self.now_fn().timestamp() * 1000), "killed": False, "kill_reason": None,
                "fees_total": 0.0, "funding_total": 0.0, "slippage_total": 0.0, "history": [],
                "days": {}, "today_ops": 0, "slips_bps": [], "unconfirmed": 0, "mismatch_rebalances": 0,
                "cut_code": None}

    def save(self, st):
        p = self.path("state.json")
        with open(p + ".tmp", "w") as f:
            json.dump(st, f, indent=1)
        os.replace(p + ".tmp", p)

    def killed(self, st):
        return st["killed"] or os.path.exists(self.path("KILL")) or os.path.exists(self.path("KILLED"))

    # ------------------------------------------------------------------ contabilidad propia de la estrategia
    def equity(self, st, marks):
        return st["cash"] + sum(p["qty"] * marks[s] for s, p in st["pos"].items())

    def apply_fill(self, st, sym, fill, mid):
        q, avg = fill["qty"], fill["avg"]
        st["cash"] -= q * avg + fill["fee"]
        p = st["pos"].get(sym, {"qty": 0.0})
        nq = p["qty"] + q
        if abs(nq) * avg < 1e-9:
            st["pos"].pop(sym, None)
        else:
            st["pos"][sym] = {"qty": nq}
        slip = (avg - mid) / mid * (1 if q > 0 else -1)
        st["fees_total"] += fill["fee"]
        st["slippage_total"] += abs(q) * mid * slip
        st["slips_bps"] = (st["slips_bps"] + [round(slip * 1e4, 4)])[-100:]
        return slip

    def marks(self, st, extra=()):
        return {s: self.b.mid(s) for s in set(st["pos"]) | set(extra)}

    def collect_funding(self, st):
        now_ms = int(self.now_fn().timestamp() * 1000)
        got = self.b.funding_since(st["last_funding_ms"])
        own = {s: v for s, v in got.items() if s in st["pos"] or s in (self.cfg["symbols"] or ())}
        for v in own.values():
            st["cash"] += v
            st["funding_total"] += v
        st["last_funding_ms"] = now_ms
        return own

    # ------------------------------------------------------------------ órdenes
    def send(self, st, sym, dq, reduce_only, rec):
        """Manda dq partido en órdenes de <= max_order_usd. Devuelve lo ejecutado."""
        meta = self.b.meta(sym)
        mid = self.b.mid(sym)
        step = meta["step"]
        chunk = max(step, math.floor(self.cfg["max_order_usd"] / mid / step) * step)
        left, done = abs(dq), 0.0
        sign = 1 if dq > 0 else -1
        while left >= step - 1e-12:
            q = min(chunk, left)
            q = math.floor(q / step + 1e-9) * step
            if q <= 0:
                break
            if not reduce_only and q * mid < meta["min_notional"]:
                self.log(f"ORDEN omitida {sym} {q:g}: nocional {q * mid:.2f} < mínimo {meta['min_notional']}")
                break
            fill = self.b.market(sym, sign * q, reduce_only=reduce_only)
            slip = self.apply_fill(st, sym, fill, mid)
            self.save(st)  # cada fill queda en disco: si algo falla a mitad, el libro no pierde lo ejecutado
            rec["orders"].append({"symbol": sym, "side": "BUY" if sign > 0 else "SELL", "qty": abs(fill["qty"]),
                                  "mid": mid, "avg": fill["avg"], "fee": round(fill["fee"], 6),
                                  "slippage_pct": round(slip * 100, 4), "reduce_only": reduce_only,
                                  "order_id": fill.get("order_id")})
            rec["fees"] += fill["fee"]
            rec["slippage_cost"] += abs(fill["qty"]) * mid * slip
            rec["traded_notional"] += abs(fill["qty"]) * mid
            self.log(f"ORDEN {sym} {'BUY' if sign > 0 else 'SELL'} {abs(fill['qty']):g} avg={fill['avg']:g} "
                     f"mid={mid:g} slip={slip:.4%} fee={fill['fee']:.4f} reduceOnly={reduce_only}")
            left -= abs(fill["qty"])
            done += fill["qty"]
            if left > step:
                mid = self.b.mid(sym)
        return done

    def flatten(self, st, rec, reason):
        """Cierra todas las posiciones de la estrategia (según el exchange, no solo el libro propio)."""
        self.log(f"CORTE {reason}: se cierra todo y la estrategia queda apagada")
        ex = self.b.positions()
        syms = set(st["pos"]) | ({s for s in ex if s in self.cfg["symbols"]} if self.cfg["symbols"] else set())
        errors = []
        for s in sorted(syms):
            q = ex.get(s, 0.0)
            if q:
                try:
                    self.send(st, s, -q, True, rec)
                except BrokerError as e:
                    errors.append(f"{s}: {e}")
                    self.log(f"ERROR al cerrar {s}: {e}")
            if not self.b.positions().get(s):
                st["pos"].pop(s, None)
        st["killed"], st["kill_reason"] = True, reason
        st["cut_code"] = reason.split()[0] if reason[:1] == "C" else None
        with open(self.path("KILLED"), "w") as f:
            f.write(f"{self.now_fn().isoformat()} {reason}\n")
        rec["killed"], rec["kill_reason"], rec["kill_errors"] = True, reason, errors
        return not errors

    # ------------------------------------------------------------------ conciliación
    def reconcile(self, st, target_qty=None):
        """Exchange vs libro propio y vs objetivo. Alerta si difieren más que reconcile_tol_pct del capital."""
        ex = self.b.positions()
        own = {s: p["qty"] for s, p in st["pos"].items()}
        tgt = own if target_qty is None else target_qty
        syms = set(own) | set(tgt) | ({s for s in ex if s in self.cfg["symbols"]} if self.cfg["symbols"] else set())
        tol = self.cfg["reconcile_tol_pct"] * st["capital"]
        diffs = []
        for s in sorted(syms):
            px = self.b.mid(s)
            e, o, t = ex.get(s, 0.0), own.get(s, 0.0), tgt.get(s, 0.0)
            if abs(e - o) * px > tol or abs(e - t) * px > tol:
                diffs.append({"symbol": s, "exchange": e, "ledger": o, "target": t,
                              "diff_usd": round(max(abs(e - o), abs(e - t)) * px, 2)})
        if diffs:
            self.log("ALERTA conciliación: exchange != objetivo " + json.dumps(diffs))
        else:
            self.log(f"CONCILIACIÓN ok ({len(syms)} símbolos)")
        return {"ok": not diffs, "diffs": diffs}

    # ------------------------------------------------------------------ ciclo
    def target_qty(self, weights, eq):
        w = {s: float(v) for s, v in weights.items() if v}
        if self.cfg["symbols"]:
            bad = set(w) - set(self.cfg["symbols"])
            if bad:
                raise ConfigError(f"la estrategia pidió símbolos fuera de symbols: {sorted(bad)}")
        base = min(eq, self.cfg["capital_usd"])  # nunca se dimensiona sobre ganancias por encima del capital
        gross = sum(abs(v) for v in w.values())
        scale = min(1.0, self.cfg["max_leverage"] / gross) if gross else 1.0
        if scale < 1:
            self.log(f"TOPE apalancamiento: bruto {gross:.2f}x > {self.cfg['max_leverage']}x, se escala x{scale:.3f}")
        out = {}
        for s, v in w.items():
            step = self.b.meta(s)["step"]
            q = v * scale * base / self.b.mid(s)
            out[s] = math.floor(abs(q) / step + 1e-9) * step * (1 if q > 0 else -1)
        return out

    def check_limits(self, st, eq, rec):
        st["peak"] = max(st["peak"], eq)
        dd = eq / st["peak"] - 1  # C1: pico a valle (CRITERIO §7.2), marcado a mercado y neto de costos
        day = eq / st["day_start_equity"] - 1
        rec.update({"drawdown_pct": round(dd * 100, 4), "day_return_pct": round(day * 100, 4),
                    "pnl_from_start_pct": round((eq / st["capital"] - 1) * 100, 4)})
        if os.path.exists(self.path("KILL")):
            return "KILL manual"
        if dd <= -self.cfg["max_drawdown_pct"]:
            return f"C1 drawdown {dd:.2%} <= -{self.cfg['max_drawdown_pct']:.2%}"
        if day <= -self.cfg["max_daily_loss_pct"]:
            return f"C2 pérdida diaria {day:.2%} <= -{self.cfg['max_daily_loss_pct']:.2%}"
        rules = self.cfg.get("rules") or pc.RULES_DEFAULT
        return pc.c3a_slippage(st["slips_bps"], rules["deviation"]) or pc.c3d_state(
            max(st["unconfirmed"], st["mismatch_rebalances"]), rules)

    def close_day(self, st, eq0, today):
        """Cierra el día UTC anterior en st["days"] y mira los cortes diarios/semanales (C3b, C3c, C4)."""
        reason = None
        if st["day"] is not None:
            st["days"][st["day"]] = {"ret": round((eq0 - st["day_start_equity"]) / st["capital"], 8),
                                     "ops": st["today_ops"]}
            rules = self.cfg.get("rules") or pc.RULES_DEFAULT
            shadow = pc.read_shadow(self.cfg.get("shadow_csv"))
            if shadow is None:
                if self.cfg.get("shadow_csv"):
                    self.log(f"AVISO sin datos de la sombra en {self.cfg['shadow_csv']}: C3b/C3c no se evalúan hoy")
            else:
                dev = rules["deviation"]
                reason = (pc.c3b_pnl_vs_shadow(st["days"], shadow, st["capital"], dev)
                          or pc.c3c_ops_vs_shadow(st["days"], shadow, dev))
            reason = reason or pc.c4_futility(st["days"], self.cfg.get("sr_p_daily"), rules)
        st["day"], st["day_start_equity"], st["today_ops"] = today, eq0, 0
        return reason

    def tick(self, rebalance=False, weights=None):
        now = self.now_fn()
        st = self.load()
        today = now.date().isoformat()
        rec = {"strategy": self.cfg["name"], "mode": self.cfg["mode"], "base_url": self.cfg["base_url"],
               "run_utc": now.isoformat(timespec="seconds"), "rebalance": rebalance, "orders": [], "fees": 0.0,
               "slippage_cost": 0.0, "traded_notional": 0.0, "killed": False}
        if st["killed"] or os.path.exists(self.path("KILLED")):
            self.log(f"APAGADA ({st.get('kill_reason')}): no opera. Para volver: rearm (lo decide la persona)")
            rec.update({"killed": True, "kill_reason": st.get("kill_reason")})
            return rec
        try:
            funding = self.collect_funding(st)
            marks = self.marks(st)
            ex_pos = self.b.positions()
        except BrokerError as e:  # C3d: el bot no puede confirmar su estado
            st["unconfirmed"] += 1
            self.log(f"ALERTA estado sin confirmar ({st['unconfirmed']} ciclos): {e}")
            reason = pc.c3d_state(st["unconfirmed"], self.cfg.get("rules") or pc.RULES_DEFAULT)
            if reason:
                try:
                    self.flatten(st, rec, reason)
                except BrokerError as e2:  # no se pudo cerrar: queda apagada igual y el KILL se reintenta a mano
                    st["killed"], st["kill_reason"], st["cut_code"] = True, reason, "C3d"
                    with open(self.path("KILLED"), "w") as f:
                        f.write(f"{now.isoformat()} {reason} (cierre falló: {e2})\n")
                    rec.update({"killed": True, "kill_reason": reason, "kill_errors": [str(e2)]})
                    self.log(f"ERROR al cerrar tras C3d: {e2}. Correr kill cuando vuelva el exchange")
            self.save(st)
            return rec
        st["unconfirmed"] = 0
        rec["exchange_positions"] = {s: q for s, q in ex_pos.items()
                                     if not self.cfg["symbols"] or s in self.cfg["symbols"]}
        eq0 = self.equity(st, marks)
        day_reason = None
        if st["day"] != today:  # nuevo día UTC: se cierra el anterior y el tope diario se mide desde aquí
            day_reason = self.close_day(st, eq0, today)
        rec.update({"equity_before": round(eq0, 4), "funding": {s: round(v, 6) for s, v in funding.items()},
                    "funding_total": round(sum(funding.values()), 6)})
        reason = self.check_limits(st, eq0, rec) or day_reason
        if reason:
            self.flatten(st, rec, reason)
        elif rebalance:
            if weights is None:
                weights = load_strategy(self.cfg)(now, **self.cfg["strategy_args"])
            tq = self.target_qty(weights, eq0)
            rec["target_weights"] = weights
            rec["target_qty"] = tq
            ex = self.b.positions()
            for s in sorted(set(tq) | set(st["pos"])):
                cur, tgt = ex.get(s, 0.0), tq.get(s, 0.0)
                if cur and tgt and cur * tgt < 0:  # invertir: primero cerrar con reduceOnly
                    self.send(st, s, -cur, True, rec)
                    cur = 0.0
                dq = tgt - cur
                if abs(dq) * self.b.mid(s) < 1e-9 or abs(dq) < self.b.meta(s)["step"] - 1e-12:
                    continue
                st["today_ops"] += 1  # una operación = un símbolo que cambia en el rebalanceo (como la sombra)
                reduce = bool(cur) and abs(tgt) < abs(cur) and cur * dq < 0
                if reduce:
                    self.send(st, s, dq, True, rec)
                else:
                    self.b.set_leverage(s, max(1, math.ceil(self.cfg["max_leverage"])))
                    self.send(st, s, dq, False, rec)
            rec["reconcile"] = self.reconcile(st, tq)
            # C3d: un descuadre que sigue en el rebalanceo siguiente corta (lo mira check_limits abajo)
            st["mismatch_rebalances"] = 0 if rec["reconcile"]["ok"] else st["mismatch_rebalances"] + 1
            # el corte también se mira después de operar (comisiones + slippage pueden cruzar el umbral)
            eq1 = self.equity(st, self.marks(st))
            reason = self.check_limits(st, eq1, rec)
            if reason:
                self.flatten(st, rec, reason)
        eq = self.equity(st, self.marks(st))
        st["peak"] = max(st["peak"], eq)
        rec["cut_code"] = st.get("cut_code") if rec["killed"] else None
        cost = rec["fees"] + rec["slippage_cost"]
        rec.update({
            "equity": round(eq, 4), "pnl_net_total": round(eq - st["capital"], 4),
            "pnl_net_day": round(eq - st["day_start_equity"], 4), "fees": round(rec["fees"], 6),
            "slippage_cost": round(rec["slippage_cost"], 6), "traded_notional": round(rec["traded_notional"], 2),
            "cost_per_side_real_pct": round(cost / rec["traded_notional"] * 100, 4) if rec["traded_notional"] else None,
            "slippage_assumed_pct": self.cfg["slippage_assumed_pct"],
            "positions": {s: p["qty"] for s, p in st["pos"].items()},
            "fees_total": round(st["fees_total"], 6), "funding_total_to_date": round(st["funding_total"], 6),
            "slippage_total": round(st["slippage_total"], 6),
        })
        if rec["orders"] or rec["killed"] or rebalance:
            st["history"].append({k: rec.get(k) for k in ("run_utc", "equity", "pnl_net_day", "fees", "slippage_cost",
                                                           "funding_total", "killed")})
            self.write_daily(rec)
        self.save(st)
        self.log(f"TICK equity={eq:.2f} pnl_total={rec['pnl_net_total']:+.2f} dd={rec.get('drawdown_pct')}% "
                 f"día={rec.get('day_return_pct')}% órdenes={len(rec['orders'])} killed={rec['killed']}")
        return rec

    def write_daily(self, rec):
        """Un archivo por día UTC con todos los eventos del día (mismo contenido que el log diario del paper)."""
        p = self.path("daily", rec["run_utc"][:10] + ".json")
        day = _read_json(p) if os.path.exists(p) else {"strategy": self.cfg["name"], "events": []}
        day["events"].append(rec)
        for k in ("fees", "slippage_cost", "funding_total", "traded_notional"):
            day[k] = round(sum(e.get(k) or 0 for e in day["events"]), 6)
        day["ops"] = sum(len(e["orders"]) for e in day["events"])
        day["equity"] = rec["equity"]
        day["pnl_net_day"] = rec["pnl_net_day"]
        day["killed"] = rec["killed"]
        with open(p, "w") as f:
            json.dump(day, f, indent=1)

    def kill(self):
        """KILL manual: crea var/KILL y cierra todo ya (no espera al próximo tick)."""
        open(self.path("KILL"), "w").close()
        st = self.load()
        rec = {"strategy": self.cfg["name"], "mode": self.cfg["mode"], "run_utc": self.now_fn().isoformat(timespec="seconds"),
               "rebalance": False, "orders": [], "fees": 0.0, "slippage_cost": 0.0, "traded_notional": 0.0}
        ok = self.flatten(st, rec, "KILL manual")
        eq = self.equity(st, self.marks(st))
        rec.update({"equity": round(eq, 4), "pnl_net_total": round(eq - st["capital"], 4),
                    "pnl_net_day": round(eq - st["day_start_equity"], 4), "funding_total": 0.0,
                    "positions": {s: p["qty"] for s, p in st["pos"].items()}})
        self.write_daily(rec)
        self.save(st)
        return ok, rec

    def rearm(self, ref=None):
        """Vuelve a encender. Tras un corte C1-C5 exige `ref` (aprobación o decisión de la persona, p. ej. #a-12):
        C1/C4 no se reintentan en el piloto, C3 pide 1 semana de paper limpia + aprobación nueva, C5 decisión nueva."""
        st = self.load()
        code = st.get("cut_code")
        if code and not ref:
            rule = "no se reintenta en este piloto" if code in pc.NO_RETRY else "pide una aprobación nueva"
            raise ConfigError(f"rearm bloqueado: el corte fue {code} ({st.get('kill_reason')}); {rule}. "
                              "Pasar --ref con la aprobación/decisión de la persona")
        if os.path.exists(self.path("PILOT_KILLED")) and not ref:
            raise ConfigError("rearm bloqueado: el piloto entero está cortado (C5); requiere --ref")
        if ref:
            self.log(f"REARM tras {code or 'KILL'} con referencia {ref}")
        if os.path.exists(self.path("PILOT_KILLED")):
            os.remove(self.path("PILOT_KILLED"))
        st["killed"], st["kill_reason"], st["cut_code"] = False, None, None
        st["unconfirmed"] = st["mismatch_rebalances"] = 0
        for f in ("KILL", "KILLED"):
            if os.path.exists(self.path(f)):
                os.remove(self.path(f))
        self.save(st)
        self.log("REARM: la estrategia vuelve a operar en el próximo tick")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("tick")
    t.add_argument("--rebalance", action="store_true")
    for c in ("kill", "status", "reconcile"):
        sub.add_parser(c)
    sub.add_parser("rearm").add_argument("--ref", help="aprobación o decisión de la persona (obligatoria tras C1-C5)")
    a = ap.parse_args(argv)
    cfg = load_config(a.config)
    ex = Executor(cfg, make_broker(cfg))
    if a.cmd == "tick":
        try:
            ex.tick(rebalance=a.rebalance)
        except Exception as e:  # noqa: BLE001
            ex.log(f"ERROR {e!r}")
            raise
    elif a.cmd == "kill":
        ok, _ = ex.kill()
        sys.exit(0 if ok else 1)
    elif a.cmd == "status":
        st = ex.load()
        print(json.dumps({k: st.get(k) for k in ("capital", "cash", "pos", "peak", "killed", "kill_reason", "cut_code",
                                                  "fees_total", "funding_total", "slippage_total", "unconfirmed",
                                                  "mismatch_rebalances")}, indent=1))
        print(json.dumps({"limits": {k: cfg.get(k) for k in ("max_drawdown_pct", "max_daily_loss_pct", "sr_p_daily",
                                                              "shadow_csv", "limits_source")}}, indent=1))
    elif a.cmd == "reconcile":
        r = ex.reconcile(ex.load())
        sys.exit(0 if r["ok"] else 2)
    elif a.cmd == "rearm":
        ex.rearm(a.ref)


if __name__ == "__main__":
    main()
