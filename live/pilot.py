"""C5 (CRITERIO v2.2 §7.2): tope de pérdida del piloto entero, sumando todas las estrategias en real.

  python3 -m live.pilot --config live/configs/pilot.json tick    # cada 15 min, después de los tick de cada estrategia
  python3 -m live.pilot --config live/configs/pilot.json status

pilot.json:
  {"name": "piloto-1", "cut_pilot": -0.42, "configs": ["live/configs/e6.json", ...]}
  cut_pilot = 1,5 × maxDD del backtest combinado con los pesos 1/σ (`_pilot.cut_pilot` de pilot_limits.py), como
  fracción del capital total del piloto (negativo = pérdida).
Si la pérdida acumulada (suma de equity / suma de capital asignado − 1) llega al tope, cierra con reduceOnly todas
las estrategias, escribe PILOT_KILLED en cada var/<name>/ y ninguna vuelve sin `rearm --ref <decisión de la persona>`.
"""
import argparse
import json
import os
import sys

from live import executor as lx
from live import pilot_cuts as pc


def load_pilot(path):
    with open(path) as f:
        p = json.load(f)
    cut = p.get("cut_pilot")
    if not isinstance(cut, (int, float)) or not (-1 < cut < 0) or not p.get("configs"):
        raise lx.ConfigError("pilot.json necesita configs y cut_pilot en (-1, 0)")
    return p


def build(pilot, make_broker=lx.make_broker):
    out = []
    for c in pilot["configs"]:
        cfg = lx.load_config(pc.resolve(c))
        out.append(lx.Executor(cfg, make_broker(cfg)))
    return out


def tick(pilot, executors):
    eqs, caps = [], []
    for e in executors:
        st = e.load()
        eqs.append(e.equity(st, e.marks(st)))  # una estrategia ya cortada tiene equity = cash (sin posiciones)
        caps.append(st["capital"])
    reason = pc.c5_pilot(eqs, caps, pilot["cut_pilot"])
    res = {"pilot": pilot.get("name"), "equity": round(sum(eqs), 4), "capital": sum(caps),
           "loss_pct": round((sum(eqs) / sum(caps) - 1) * 100, 4), "cut": reason, "errors": []}
    if reason:
        for e in executors:
            st = e.load()
            rec = {"orders": [], "fees": 0.0, "slippage_cost": 0.0, "traded_notional": 0.0}
            with open(e.path("PILOT_KILLED"), "w") as f:
                f.write(reason + "\n")
            if not e.flatten(st, rec, reason):
                res["errors"] += rec.get("kill_errors", [])
            e.save(st)
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("cmd", choices=["tick", "status"])
    a = ap.parse_args(argv)
    pilot = load_pilot(a.config)
    exs = build(pilot)
    if a.cmd == "status":
        print(json.dumps({"pilot": pilot.get("name"), "cut_pilot": pilot["cut_pilot"],
                          "strategies": [{"name": e.cfg["name"], "killed": e.load()["killed"],
                                          "pilot_killed": os.path.exists(e.path("PILOT_KILLED"))} for e in exs]},
                         indent=1))
        return
    res = tick(pilot, exs)
    print(json.dumps(res, ensure_ascii=False))
    sys.exit(1 if res["errors"] else 0)


if __name__ == "__main__":
    main()
