"""Re-corrida final (R) sobre la rama integrada, harness 69ff2e3, OT_DATA_END fijo.

Uso: python review/final_rerun.py run      -> corre tests/K*.py oficiales (salvo SKIP) en paralelo, logs en /tmp/r3_final/logs
     python review/final_rerun.py compare  -> compara contra la foto previa (/tmp/r3_final/before) y escribe
                                              review/FINAL-RERUN.md + review/final_rerun_drift.csv

Antes de `run`, la foto previa se toma con `snapshot` (copia results/K*.json a /tmp/r3_final/before).
Sin BigQuery: GOOGLE_APPLICATION_CREDENTIALS apunta a un archivo inexistente; una consulta fuera de caché falla en vez de facturar.
"""
import csv
import json
import os
import pathlib
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parents[1]
RES, TESTS = ROOT / "results", ROOT / "tests"
WORK = pathlib.Path("/tmp/r3_final")
BEFORE, LOGS = WORK / "before", WORK / "logs"
DATA_END = "2026-10-28T00:00Z"
SKIP = {"K2-11"}           # TL: entra cuando T5 entregue y R haga la re-corrida independiente
FIRST = ["K1-15", "K1-25"]  # leaderboard de Hyperliquid cacheado por fecha UTC: correr antes de las 00:00 UTC
TIMEOUT = 2700


def official():
    return sorted(p.stem for p in RES.glob("K*.json") if (TESTS / f"{p.stem}.py").exists() and p.stem not in SKIP)


def snapshot():
    BEFORE.mkdir(parents=True, exist_ok=True)
    for p in RES.glob("K*.json"):
        shutil.copy(p, BEFORE / p.name)
    print("foto previa:", len(list(BEFORE.glob("*.json"))))


def run_one(hid):
    env = {**os.environ, "OT_DATA_END": DATA_END, "GOOGLE_APPLICATION_CREDENTIALS": "/nonexistent/no-bigquery.json"}
    t0 = time.time()
    with open(LOGS / f"{hid}.log", "w") as fh:
        try:
            r = subprocess.run([sys.executable, str(TESTS / f"{hid}.py")], cwd=TESTS, env=env, stdout=fh, stderr=subprocess.STDOUT, timeout=TIMEOUT)
            code = r.returncode
        except subprocess.TimeoutExpired:
            code = "timeout"
    return hid, code, round(time.time() - t0)


def run(workers=4):
    LOGS.mkdir(parents=True, exist_ok=True)
    ids = official()
    order = [h for h in FIRST if h in ids] + [h for h in ids if h not in FIRST]
    status = {}
    for h in [h for h in FIRST if h in ids]:     # primero y en serie
        hid, code, s = run_one(h)
        status[hid] = (code, s)
        print(hid, code, s, flush=True)
    with ThreadPoolExecutor(workers) as ex:
        for hid, code, s in ex.map(run_one, [h for h in order if h not in status]):
            status[hid] = (code, s)
            print(hid, code, s, flush=True)
    json.dump(status, open(WORK / "status.json", "w"), indent=1)
    print("fallas:", {k: v for k, v in status.items() if v[0] != 0})


def g(d, *ks):
    for k in ks:
        if not isinstance(d, dict):
            return None
        d = d.get(k)
    return d


def prim_summary(d):
    """Resumen de la variante primaria con independencia del tipo (continuous / event / panel)."""
    for v in d.get("variants_tested") or []:
        if v.get("primary"):
            return v.get("summary") or {}
    return {}


def row(d):
    p = d.get("primary") or {}
    s = prim_summary(d)
    reasons = " | ".join(d.get("verdict_reasons") or [])
    oos = p.get("oos_mean", s.get("oos_mean", p.get("oos_ic", s.get("oos_ic"))))
    return {
        "verdict": d.get("verdict"), "auto": d.get("verdict_auto"), "p": g(d, "checks", "p"),
        "phase_ok": g(d, "checks", "phase_ok"), "oos_ok": g(d, "checks", "oos_ok"), "oos": oos,
        "n": p.get("n_events", p.get("n")), "n_no_placebo": p.get("n_events_no_placebo", p.get("n_without_placebo")),
        "sharpe": p.get("sharpe", s.get("sharpe")), "pnl_total": p.get("pnl_total", s.get("pnl_total")),
        "coverage": p.get("pnl_coverage"), "data_end": d.get("data_end"), "no_eval": "NO-EVALUABLE" in reasons,
        "override": bool(d.get("override_reason")), "git_commit": d.get("git_commit"), "harness": d.get("harness_version"),
    }


def sign(x):
    return None if x is None else (1 if x > 0 else -1 if x < 0 else 0)


def compare():
    status = json.load(open(WORK / "status.json")) if (WORK / "status.json").exists() else {}
    rows, flags = [], []
    for hid in sorted(set(official()) | SKIP):
        b = json.load(open(BEFORE / f"{hid}.json")) if (BEFORE / f"{hid}.json").exists() else None
        a = json.load(open(RES / f"{hid}.json")) if (RES / f"{hid}.json").exists() else None
        if b is None or a is None:
            continue
        rb, ra = row(b), row(a)
        rerun = a.get("generated_at") != b.get("generated_at")
        dp = None if rb["p"] is None or ra["p"] is None else round(ra["p"] - rb["p"], 4)
        why = []
        if hid in SKIP:
            why.append("fuera de esta pasada")
        elif not rerun:
            why.append(f"NO RE-CORRIDA ({status.get(hid, ['sin estado'])[0]})")
        else:
            if ra["no_eval"] and not ra["override"]:
                why.append("NO-EVALUABLE sin override")
            if (ra["n_no_placebo"] or 0) > 0:
                why.append(f"n_events_no_placebo={ra['n_no_placebo']}")
            if dp is not None and abs(dp) > 0.02:
                why.append(f"|Δp|={abs(dp):.3f}")
            if rb["p"] is not None and ra["p"] is not None and (rb["p"] < 0.05) != (ra["p"] < 0.05):
                why.append("cruza 0.05")
            if (rb["p"] is None) != (ra["p"] is None):
                why.append("p aparece/desaparece")
            if rb["phase_ok"] is not None and ra["phase_ok"] != rb["phase_ok"]:
                why.append("cambia phase_ok")
            if sign(rb["oos"]) is not None and sign(ra["oos"]) != sign(rb["oos"]):
                why.append("cambia signo OOS")
            if ra["auto"] != rb["auto"]:
                why.append(f"auto {rb['auto']}→{ra['auto']}")
            if ra["verdict"] != rb["verdict"]:
                why.append(f"VEREDICTO {rb['verdict']}→{ra['verdict']}")
            if not ra["data_end"]:
                why.append("data_end vacío")
        if hid in ("K3-24", "K2-09", "K2-25"):
            why.append("revisión obligatoria")
        rows.append({"id": hid, "tester": (a.get("tester") or "")[:22], "verdict_before": rb["verdict"], "verdict_after": ra["verdict"],
                     "p_before": rb["p"], "p_after": ra["p"], "dp": dp, "phase_ok_before": rb["phase_ok"], "phase_ok_after": ra["phase_ok"],
                     "oos_before": rb["oos"], "oos_after": ra["oos"], "auto_before": rb["auto"], "auto_after": ra["auto"],
                     "n_before": rb["n"], "n_after": ra["n"], "n_no_placebo": ra["n_no_placebo"],
                     "sharpe_before": rb["sharpe"], "sharpe_after": ra["sharpe"], "coverage": ra["coverage"], "data_end": ra["data_end"],
                     "harness": ra["harness"], "git_commit": ra["git_commit"], "flags": "; ".join(why)})
        if why and why != ["revisión obligatoria"] or hid in ("K3-24", "K2-09", "K2-25"):
            flags.append(rows[-1])
    out = ROOT / "review" / "final_rerun_drift.csv"
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} filas -> {out}; marcadas: {len(flags)}")
    for f in flags:
        print(f"  {f['id']:6} {f['verdict_before']}→{f['verdict_after']} p {f['p_before']}→{f['p_after']} | {f['flags']}")


if __name__ == "__main__":
    {"snapshot": snapshot, "run": run, "compare": compare}[sys.argv[1]]()
