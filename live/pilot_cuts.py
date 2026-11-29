"""Cortes C1-C5 del piloto real chico (CRITERIO v2.2 §7.2) y carga de research/validation/pilot_limits.json.

Funciones puras (sin exchange): el ejecutor les pasa su estado y aplica el corte. Cada una devuelve None o un motivo
que empieza con el código del corte ("C3a ...") para que el log y el rearm sepan qué regla disparó.

Umbrales (salvo los de cada estrategia) salen de `rules` en pilot_limits.json; si no hay archivo se usan los de §7.2.
"""
import csv
import json
import math
import os

RULES_DEFAULT = {
    "deviation": {"min_ops": 20, "rel": 0.25, "abs_floor": 0.005, "ops_miss_max": 0.10, "ops_window_weeks": 4,
                  "slip_bps_max": 4.0, "slip_window_fills": 20},
    "state_unconfirmed_cycles_max": 2,
    "futility_z": -2.326,
    "futility_from_day": 14,
}
NO_RETRY = ("C1", "C4", "C5")  # §7.2: C1 y C4 no se reintentan; C5 pide una decisión nueva de la persona
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class LimitsError(ValueError):
    pass


def resolve(path, base=REPO):
    return path if os.path.isabs(path) else os.path.join(base, path)


def load_limits(spec):
    """spec = {"file": ruta, "id": "E6"} -> (entrada de la estrategia, reglas). Falla si la estrategia no está cargada:
    una estrategia sin su entrada en `strategies` no cumplió §7.1 y no puede ir a real con estos topes."""
    p = resolve(spec["file"])
    with open(p) as f:
        doc = json.load(f)
    sid = spec["id"]
    ent = (doc.get("strategies") or {}).get(sid)
    if not ent:
        raise LimitsError(f"{sid} no está en strategies de {p}: no es elegible para el piloto (CRITERIO §7.1)")
    for k in ("cut_drawdown", "cut_daily_loss"):
        v = ent.get(k)
        if not isinstance(v, (int, float)) or not (-1 < v < 0):
            raise LimitsError(f"{sid}.{k} debe ser una fracción negativa en (-1, 0); vino {v!r}")
    rules = dict(RULES_DEFAULT)
    rules.update({k: v for k, v in (doc.get("rules") or {}).items() if k in RULES_DEFAULT and k != "deviation"})
    rules["deviation"] = dict(RULES_DEFAULT["deviation"], **((doc.get("rules") or {}).get("deviation") or {}))
    return ent, rules


def apply_limits(cfg):
    """Rellena max_drawdown_pct / max_daily_loss_pct (y sr_p_daily) desde pilot_limits. C2: gana el más estricto."""
    spec = cfg.get("pilot_limits")
    if not spec:
        cfg.setdefault("rules", RULES_DEFAULT)
        return cfg
    ent, rules = load_limits(spec)
    cfg["rules"] = rules
    cfg["max_drawdown_pct"] = abs(ent["cut_drawdown"])
    day = abs(ent["cut_daily_loss"])
    own = cfg.get("max_daily_loss_pct")
    cfg["max_daily_loss_pct"] = min(day, own) if own else day
    if cfg.get("sr_p_daily") is None and ent.get("sr_p_daily") is not None:
        cfg["sr_p_daily"] = ent["sr_p_daily"]
    cfg["limits_source"] = f"{spec['file']}#{spec['id']}"
    return cfg


def read_shadow(path):
    """CSV de la sombra (contrato de §5.6): date, pnl_shadow (fracción del capital asignado), ops_shadow."""
    if not path or not os.path.exists(resolve(path)):
        return None
    out = {}
    with open(resolve(path)) as f:
        for r in csv.DictReader(f):
            out[r["date"]] = {"ret": float(r["pnl_shadow"]), "ops": int(float(r.get("ops_shadow") or 0))}
    return out


# ---------------------------------------------------------------------- C3 desvío de ejecución
def c3a_slippage(slips_bps, dev):
    n = int(dev["slip_window_fills"])
    if len(slips_bps) < n:
        return None
    m = sum(slips_bps[-n:]) / n
    if m > dev["slip_bps_max"]:
        return f"C3a slippage medio {m:.2f} bps en las últimas {n} órdenes > {dev['slip_bps_max']} bps"
    return None


def c3b_pnl_vs_shadow(days, shadow, capital, dev):
    common = sorted(set(days) & set(shadow))
    if sum(shadow[d]["ops"] for d in common) < dev["min_ops"]:
        return None
    real = sum(days[d]["ret"] for d in common) * capital
    sh = sum(shadow[d]["ret"] for d in common) * capital
    band = max(dev["abs_floor"] * capital, dev["rel"] * abs(sh))
    if abs(real - sh) > band:
        return f"C3b PnL real {real:+.2f} vs sombra {sh:+.2f} USD: diferencia {abs(real - sh):.2f} > banda {band:.2f}"
    return None


def c3c_ops_vs_shadow(days, shadow, dev):
    common = sorted(set(days) & set(shadow))[-7 * int(dev["ops_window_weeks"]):]
    ops_s = sum(shadow[d]["ops"] for d in common)
    if ops_s < dev["min_ops"]:
        return None
    ops_r = sum(days[d]["ops"] for d in common)
    miss = abs(ops_r - ops_s) / ops_s
    if miss > dev["ops_miss_max"]:
        return f"C3c operaciones real {ops_r} vs sombra {ops_s}: diferencia {miss:.1%} > {dev['ops_miss_max']:.0%}"
    return None


def c3d_state(unconfirmed, rules):
    n = int(rules["state_unconfirmed_cycles_max"])
    if unconfirmed >= n:
        return f"C3d estado sin confirmar {unconfirmed} ciclos seguidos (máx. {n})"
    return None


# ---------------------------------------------------------------------- C4 futilidad
def z_futility(rets, sr_p):
    T = len(rets)
    if T < 2:
        return None
    m = sum(rets) / T
    sd = math.sqrt(sum((r - m) ** 2 for r in rets) / (T - 1))
    if sd == 0:
        return None
    return (m - sr_p * sd) / (sd / math.sqrt(T))


def c4_futility(days, sr_p, rules):
    """Se mira el día `futility_from_day` y después cada 7 días cerrados (§5.4: cada semana desde el día 14)."""
    if sr_p is None:
        return None
    T, start = len(days), int(rules["futility_from_day"])
    if T < start or (T - start) % 7:
        return None
    z = z_futility([days[d]["ret"] for d in sorted(days)], sr_p)
    if z is not None and z <= rules["futility_z"]:
        return f"C4 futilidad z_fut {z:.2f} <= {rules['futility_z']} con {T} días de real (SR_p diario {sr_p})"
    return None


# ---------------------------------------------------------------------- C5 tope del piloto
def c5_pilot(equities, capitals, cut_pilot):
    """Pérdida acumulada del piloto entero (suma de equity de las estrategias vs suma del capital asignado)."""
    cap = sum(capitals)
    loss = sum(equities) / cap - 1
    if loss <= cut_pilot:
        return f"C5 pérdida del piloto {loss:.2%} <= {cut_pilot:.2%} (1,5x maxDD combinado)"
    return None
