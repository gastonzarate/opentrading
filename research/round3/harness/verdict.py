"""Veredictos: esquema JSON fijo en research/round3/results/<ID>.json y una línea por
hipótesis en research/round3/results/<bloque>.md (K1.md, K2.md, ...).

Criterios automáticos (BACKTEST-PROTOCOL.md §Veredictos), sobre la variante PRIMARIA
(declarada antes de mirar resultados) y su horizonte primario:
- EDGE: p (no solapado, permutación; o placebo si es evento) < 0.05 tras Bonferroni por
  n_variants, signo = mecanismo, OOS mismo signo con |OOS| >= 0.3·|IS|, sobrevive vol
  (parcial mismo signo y >= 0.5× el IC crudo; en eventos: CAR normalizada por vol con
  p<0.05) y P&L neto > 0.
- DÉBIL-REAL: p bruto < 0.05 con el signo del mecanismo pero falla alguno de los otros.
- REFUTADA: el resto (null limpio, solo ventanas solapadas, signo invertido, placebo igual, o
  `phase_ok` falso: la media del IC sobre todas las fases del no solapado no tiene el signo del IC
  de la fase 0 o es < 0.5× su módulo).
El tester puede sobrescribir con `override=` + `override_reason=` (queda registrado).

Regenerar todos los .md desde los JSON (p. ej. tras un merge con conflictos):
    python -m harness.verdict rebuild        (desde research/round3)
"""
from __future__ import annotations

import datetime as dt
import json
import math
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from filelock import FileLock

from .align import data_end
from .paths import ROUND3_DIR, results_dir

SCHEMA_VERSION = 1
HARNESS_VERSION = "r3-h-1.0"
EDGE, WEAK, REFUTED, GATED, RONLY = "EDGE", "DÉBIL-REAL", "REFUTADA", "DATA-GATED", "RESEARCH-ONLY"
VERDICTS = (EDGE, WEAK, REFUTED, GATED, RONLY)
EMOJI = {EDGE: "✅", WEAK: "🟡", REFUTED: "❌", GATED: "⛔", RONLY: "🔬"}
ID_RE = re.compile(r"^(K[1-4])-(\d{2})$")
REQUIRED = ("id", "block", "title", "verdict", "verdict_reasons", "metrics", "n", "variants_tested", "n_variants",
            "data_sources", "date_range", "notes")


# ---------------------------------------------------------------- serialización
def clean(obj, ndigits: int = 6):
    """JSON-safe: numpy -> python, NaN/inf -> None, Timestamp -> ISO, descarta claves '_*'."""
    if isinstance(obj, dict):
        return {str(k): clean(v, ndigits) for k, v in obj.items() if not str(k).startswith("_")}
    if isinstance(obj, (list, tuple)):
        return [clean(v, ndigits) for v in obj]
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (float, np.floating)):
        f = float(obj)
        if not math.isfinite(f):
            return None
        return float(f"{f:.{ndigits}g}")
    if isinstance(obj, (pd.Timestamp, dt.datetime, dt.date)):
        return obj.isoformat()
    if isinstance(obj, pd.Timedelta):
        return str(obj)
    if isinstance(obj, (pd.Series, pd.DataFrame)):
        return None
    return obj


# ---------------------------------------------------------------- resumen y auto-veredicto
def _f(x):
    return None if x is None or (isinstance(x, float) and not math.isfinite(x)) else x


def summarize(res: dict) -> dict:
    """Métricas clave de un resultado de battery.continuous/event (para variants_tested y el .md)."""
    if res.get("kind") == "event":
        oos = res.get("oos", {})
        s = {"kind": "event", "window": res.get("window"), "n_events": res.get("n_events"),
             "n_raw": res.get("n_raw"), "n_unique": res.get("n_unique"), "mean_car": res.get("mean"),
             "n_without_placebo": res.get("n_without_placebo"), "placebo_mean": res.get("placebo_mean"), "p_placebo": res.get("p_placebo"),
             "hit_rate": res.get("hit_rate"),
             "is_mean": oos.get("is", {}).get("mean"), "oos_mean": oos.get("oos", {}).get("mean"),
             "oos_p": oos.get("oos", {}).get("p_placebo"),
             "volnorm_mean": res.get("vol_normalized", {}).get("mean"),
             "volnorm_p": res.get("vol_normalized", {}).get("p_placebo")}
    else:
        h = res["horizons"][res["primary"]]
        s = {"kind": "continuous", "horizon": res["primary"], "ic_overlap": h.get("ic_overlap"),
             "hac_t_overlap": h.get("hac_t_overlap"), "ic_nonoverlap": h.get("ic_nonoverlap"),
             "p_perm": h.get("p_perm"), "n_nonoverlap": h.get("n_nonoverlap"), "n_overlap": h.get("n_overlap"),
             "n_effective": h.get("n_effective"),
             "is_ic": h.get("oos", {}).get("is_ic"), "oos_ic": h.get("oos", {}).get("oos_ic"),
             "partial_ic_vol": (h.get("partial") or {}).get("ic"),
             "partial_p_vol": (h.get("partial") or {}).get("p_perm"),
             "lookahead_suspicious": (res.get("lookahead_probe") or {}).get("suspicious"),
             "phase_ok": h.get("phase_ok", True), "ic_phase_mean": (h.get("phase") or {}).get("mean"),
             "ic_phase_min": (h.get("phase") or {}).get("min"), "ic_phase_max": (h.get("phase") or {}).get("max"),
             "n_phases": (h.get("phase") or {}).get("n"), "n_phases_total": (h.get("phase") or {}).get("n_total")}
    p = res.get("pnl")
    if p:
        s.update({"pnl_total": p.get("total"), "sharpe": p.get("sharpe"), "max_dd": p.get("max_dd"),
                  "ann_return": p.get("ann_return"), "n_trades": p.get("n_trades"),
                  "pnl_coverage": p.get("coverage"), "pnl_window": [p.get("window_start"), p.get("window_end")],
                  "sharpe_bull": p.get("by_regime", {}).get("BULL", {}).get("sharpe"),
                  "sharpe_bear": p.get("by_regime", {}).get("BEAR", {}).get("sharpe")})
    return clean(s)


def auto_verdict(res: dict, n_variants: int = 1, expected_sign: int | None = None) -> tuple[str, list[str], dict]:
    s = summarize(res)
    sign = expected_sign or res.get("expected_sign")
    reasons: list[str] = []
    if s["kind"] == "event":
        eff, p = s["mean_car"], s["p_placebo"]
        is_v, oos_v = s["is_mean"], s["oos_mean"]
        vol_ok = (s["volnorm_p"] is not None and s["volnorm_p"] < 0.05 and s["volnorm_mean"] is not None
                  and np.sign(s["volnorm_mean"]) == np.sign(eff))
        vol_txt = f"CAR/vol p={s['volnorm_p']}"
        overlap_sig = False
    else:
        eff, p = s["ic_nonoverlap"], s["p_perm"]
        is_v, oos_v = s["is_ic"], s["oos_ic"]
        part = s["partial_ic_vol"]
        vol_ok = part is not None and eff is not None and np.sign(part) == np.sign(eff) and abs(part) >= 0.5 * abs(eff)
        vol_txt = f"IC parcial|vol={part}"
        overlap_sig = s["hac_t_overlap"] is not None and abs(s["hac_t_overlap"]) >= 2
    if eff is None or p is None:
        # "No evaluable" no es una refutación: el prefijo NO-EVALUABLE obliga a revisión individual.
        if s["kind"] == "event" and res.get("note"):
            return REFUTED, [f"NO-EVALUABLE: {res['note']}"], s
        return REFUTED, ["NO-EVALUABLE: sin métrica primaria calculable (muestra insuficiente)"], s
    p_adj = min(1.0, p * max(1, n_variants))
    sign_ok = np.sign(eff) == sign
    oos_ok = (is_v is not None and oos_v is not None and np.sign(oos_v) == np.sign(eff)
              and abs(oos_v) >= 0.3 * abs(is_v))
    pnl_ok = s.get("pnl_total") is not None and s["pnl_total"] > 0 and (s.get("sharpe") or 0) > 0
    checks = {"p": p, "p_adj_bonferroni": p_adj, "n_variants": n_variants, "sign_matches_mechanism": bool(sign_ok),
              "oos_ok": bool(oos_ok), "vol_ok": bool(vol_ok), "pnl_ok": bool(pnl_ok)}
    if p < 0.05 and not sign_ok:
        return REFUTED, [f"efecto significativo (p={p}) con signo INVERTIDO respecto del mecanismo"], checks
    phase_ok = s.get("phase_ok", True) is not False
    checks["phase_ok"] = bool(phase_ok)
    if p < 0.05 and not phase_ok:
        return REFUTED, [f"IC dependiente de fase: fase 0 = {eff} (p={p}) pero media de {s.get('n_phases')} fases "
                         f"= {s.get('ic_phase_mean')} [{s.get('ic_phase_min')}, {s.get('ic_phase_max')}]"], checks
    if p >= 0.05:
        if overlap_sig:
            reasons.append(f"solo aparece en ventanas solapadas (HAC t={s['hac_t_overlap']}); no solapado p={p}")
        else:
            reasons.append(f"null: p={p} (efecto {eff})")
        return REFUTED, reasons, checks
    fails = []
    if p_adj >= 0.05:
        fails.append(f"no sobrevive Bonferroni por {n_variants} variantes (p_adj={p_adj:.3g})")
    if not oos_ok:
        fails.append(f"OOS no sostiene (IS={is_v}, OOS={oos_v})")
    if not vol_ok:
        fails.append(f"no sobrevive control por vol ({vol_txt})")
    if not pnl_ok:
        fails.append(f"P&L neto no positivo (total={s.get('pnl_total')}, Sharpe={s.get('sharpe')})")
    if not fails:
        return EDGE, [f"p={p} (adj {p_adj:.3g}), signo ok, OOS ok, vol ok, P&L neto>0"], checks
    return WEAK, [f"p={p} con signo del mecanismo, pero: " + "; ".join(fails)], checks


# ---------------------------------------------------------------- escritura
def _git_commit() -> str | None:
    try:
        h = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROUND3_DIR, capture_output=True, text=True,
                           timeout=10).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "--", "harness"], cwd=ROUND3_DIR, capture_output=True,
                               text=True, timeout=10).stdout.strip()
        return h + ("-dirty" if dirty else "") if h else None
    except Exception:
        return None


def _script_path() -> str | None:
    try:
        return str(Path(sys.argv[0]).resolve().relative_to(ROUND3_DIR.parents[1]))
    except (ValueError, IndexError):
        return None


def validate(doc: dict) -> None:
    missing = [k for k in REQUIRED if k not in doc]
    if missing:
        raise ValueError(f"faltan campos: {missing}")
    if not ID_RE.match(doc["id"]):
        raise ValueError(f"id inválido {doc['id']!r} (esperado K1-07)")
    if doc["verdict"] not in VERDICTS:
        raise ValueError(f"veredicto inválido {doc['verdict']!r}; opciones {VERDICTS}")
    if not doc["data_sources"] or any(not d.get("url") for d in doc["data_sources"]):
        raise ValueError("cada fuente de datos necesita url")
    if doc["verdict"] == GATED:
        att = doc.get("attempts") or []
        if not att or any(not (a.get("source") and a.get("url") and a.get("result")) for a in att):
            raise ValueError("DATA-GATED exige attempts=[{source, url, result, price?}] por cada fuente intentada")
    if doc["verdict"] in (EDGE, WEAK, REFUTED, RONLY) and not doc["variants_tested"]:
        raise ValueError("variants_tested vacío")


def write_result(
    hid: str,
    title: str,
    *,
    variants: list[dict],
    data_sources: list[dict],
    notes: str = "",
    override: str | None = None,
    override_reason: str | None = None,
    research_only: bool = False,
    tester: str = "",
    script: str | None = None,
) -> dict:
    """variants: [{"name", "description", "result": <dict de battery>, "primary": bool}] — exactamente una primaria.
    data_sources: [{"name", "url", "range", "notes"?}].
    """
    m = ID_RE.match(hid)
    if not m:
        raise ValueError(f"id inválido {hid!r}")
    prim = [v for v in variants if v.get("primary")]
    if len(prim) != 1:
        raise ValueError("declarar exactamente una variante primary=True (antes de ver resultados)")
    prim = prim[0]
    n_var = len(variants)
    auto, reasons, checks = auto_verdict(prim["result"], n_var)
    verdict = auto
    if research_only:
        verdict = RONLY
    if override:
        if not override_reason:
            raise ValueError("override exige override_reason")
        verdict = override
    res = prim["result"]
    pnl = res.get("pnl") or {}
    if res.get("kind") == "event":
        n = {"events": res.get("n_events"), "events_raw": res.get("n_raw"), "events_unique": res.get("n_unique"),
             "placebo_candidates": res.get("n_candidates"), "trades": pnl.get("n_trades")}
        n["events_without_placebo"] = res.get("n_without_placebo")
        if res.get("note"):
            notes = (notes + " " if notes else "") + res["note"] + "."
        n["events_dup_instant"] = res.get("n_dup_instant")
        n["events_dup_bar"] = res.get("n_dup_bar")
        if (res.get("n_raw") or 0) > (res.get("n_unique") or 0):
            parts = []
            if res.get("n_dup_instant"):
                parts.append(f"{res['n_dup_instant']} por mismo instante")
            if res.get("n_dup_bar"):
                parts.append(f"{res['n_dup_bar']} por misma vela")
            notes = (notes + " " if notes else "") + (
                f"[harness] anclas duplicadas descartadas: {' y '.join(parts)} "
                f"(n_raw={res['n_raw']}, n_unique={res['n_unique']}).")
        rng = res.get("range")
    else:
        h = res["horizons"][res["primary"]]
        n = {"observations_overlap": h.get("n_overlap"), "observations_nonoverlap": h.get("n_nonoverlap"),
             "observations_effective": h.get("n_effective"), "sparse_decisions": h.get("sparse_decisions"),
             "trades": pnl.get("n_trades")}
        rng = res.get("range")
    g = pnl.get("stale_guard") or {}
    if g.get("applied"):
        notes = (notes + " " if notes else "") + (
            f"[harness] P&L sin hold/max_age explícitos: posiciones cerradas tras {g['max_age']} "
            f"(1.5 × periodicidad de la señal {g['periodicity']}).")
    doc = {
        "schema_version": SCHEMA_VERSION,
        "id": hid,
        "block": m.group(1),
        "title": title,
        "verdict": verdict,
        "verdict_auto": auto,
        "verdict_reasons": reasons,
        "checks": checks,
        "override_reason": override_reason,
        "research_only": research_only,
        "primary": {"variant": prim["name"], **summarize(res)},
        "metrics": res,
        "n": n,
        "variants_tested": [{"name": v["name"], "description": v.get("description", ""), "primary": bool(v.get("primary")),
                             "summary": summarize(v["result"])} for v in variants],
        "n_variants": n_var,
        "multiple_comparisons": {"method": "bonferroni", "p_raw": checks.get("p"), "p_adj": checks.get("p_adj_bonferroni")},
        "data_sources": data_sources,
        "date_range": {"start": rng[0] if rng else None, "end": rng[1] if rng else None},
        "data_end": res.get("data_end") or (str(data_end()) if data_end() is not None else None),
        "notes": notes,
        "script": script or _script_path(),
        "tester": tester,
        "harness_version": HARNESS_VERSION,
        "git_commit": _git_commit(),
        "generated_at": pd.Timestamp.now(tz="UTC").isoformat(timespec="seconds"),
    }
    doc = clean(doc)
    validate(doc)
    _save(doc)
    return doc


def write_data_gated(hid: str, title: str, *, attempts: list[dict], notes: str = "", tester: str = "") -> dict:
    """attempts: [{"source": "Coinglass free", "url": "...", "result": "403 / requiere plan Pro", "price": "US$29/mes"}]."""
    m = ID_RE.match(hid)
    doc = clean({
        "schema_version": SCHEMA_VERSION, "id": hid, "block": m.group(1) if m else None, "title": title,
        "verdict": GATED, "verdict_auto": GATED, "verdict_reasons": ["sin datos tras agotar fuentes"],
        "metrics": {}, "n": {}, "variants_tested": [], "n_variants": 0,
        "data_sources": [{"name": a["source"], "url": a["url"], "range": None, "notes": a.get("result")} for a in attempts],
        "attempts": attempts, "date_range": {"start": None, "end": None}, "notes": notes, "tester": tester,
        "harness_version": HARNESS_VERSION, "git_commit": _git_commit(),
        "generated_at": pd.Timestamp.now(tz="UTC").isoformat(timespec="seconds")})
    validate(doc)
    _save(doc)
    return doc


def _fmt(x, nd=3):
    if x is None:
        return "—"
    if isinstance(x, float):
        return f"{x:.{nd}g}" if abs(x) < 1e4 else f"{x:.0f}"
    return str(x)


def md_line(doc: dict) -> str:
    p = doc.get("primary") or {}
    if doc["verdict"] == GATED:
        key = "fuentes intentadas: " + ", ".join(a["source"] for a in doc.get("attempts", []))
    elif p.get("kind") == "event":
        key = (f"CAR {_fmt(p.get('mean_car'))} vs placebo {_fmt(p.get('placebo_mean'))} (p={_fmt(p.get('p_placebo'))}, "
               f"n={p.get('n_events')}) · OOS {_fmt(p.get('oos_mean'))} · CAR/vol p={_fmt(p.get('volnorm_p'))}")
    else:
        key = (f"{p.get('horizon')}: IC no-solap {_fmt(p.get('ic_nonoverlap'))} (p={_fmt(p.get('p_perm'))}, "
               f"n={p.get('n_nonoverlap')}{', n_ef=' + str(p.get('n_effective')) if p.get('n_effective') not in (None, p.get('n_nonoverlap')) else ''}) · solap {_fmt(p.get('ic_overlap'))} · OOS {_fmt(p.get('oos_ic'))} · "
               f"parcial(vol) {_fmt(p.get('partial_ic_vol'))}")
        if (p.get("n_phases") or 0) > 1:
            sg = lambda x: "—" if x is None else f"{x:+.3f}"  # noqa: E731
            key += (f" · fases μ={sg(p.get('ic_phase_mean'))} [{sg(p.get('ic_phase_min'))},{sg(p.get('ic_phase_max'))}] "
                    f"k={p.get('n_phases')}" + ("" if p.get("phase_ok") else " ⚠"))
    if p.get("sharpe") is not None:
        key += f" · Sharpe {_fmt(p.get('sharpe'), 2)} (BULL {_fmt(p.get('sharpe_bull'), 2)} / BEAR {_fmt(p.get('sharpe_bear'), 2)})"
    v = doc["verdict"]
    if any(str(r).startswith("NO-EVALUABLE") for r in doc.get("verdict_reasons") or []) and not doc.get("override_reason"):
        key = "⚠ NO-EVALUABLE (revisión individual) · " + key
    return (f"| [{doc['id']}]({doc['id']}.json) | {doc['title']} | {EMOJI[v]} {v} | {key} | "
            f"{doc.get('n_variants', 0)} | {str(doc.get('generated_at', ''))[:10]} |")


MD_HEADER = ("| id | hipótesis | veredicto | métrica primaria | variantes | fecha |\n"
             "|---|---|---|---|---|---|\n")


def _write_block_md(block: str, docs: list[dict]) -> Path:
    p = results_dir() / f"{block}.md"
    body = "".join(md_line(d) + "\n" for d in sorted(docs, key=lambda d: d["id"]))
    p.write_text(f"# Ronda 3 — resultados {block}\n\n> Generado por harness.verdict desde los JSON de esta carpeta. "
                 f"No editar a mano: `python -m harness.verdict rebuild`.\n\n" + MD_HEADER + body)
    return p


def _load_block(block: str) -> list[dict]:
    out = []
    for f in sorted(results_dir().glob(f"{block}-*.json")):
        try:
            out.append(json.loads(f.read_text()))
        except json.JSONDecodeError:
            continue
    return out


def _save(doc: dict) -> None:
    d = results_dir()
    d.mkdir(parents=True, exist_ok=True)
    with FileLock(str(d / ".results.lock"), timeout=120):
        (d / f"{doc['id']}.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n")
        _write_block_md(doc["block"], _load_block(doc["block"]))


def rebuild() -> list[Path]:
    blocks = sorted({f.name.split("-")[0] for f in results_dir().glob("K?-*.json")})
    return [_write_block_md(b, _load_block(b)) for b in blocks]


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "rebuild":
        for p in rebuild():
            print(p)
    else:
        print(__doc__)
