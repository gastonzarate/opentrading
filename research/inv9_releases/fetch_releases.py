"""Familia Investigación 10 · conteo previo (sin precios de reacción): GitHub Releases de los 47 repos de Inv #8.

Baja todas las releases (gh api, paginado) a $INV9_DATA/releases/<SYM>.json y cuenta episodios en IS (2020-01-01 →
2026-05-31) y OOS (2026-06-01 → 2026-10-31) con perp USDT-M vivo ese día (primera vela diaria en allperps_daily.pkl).
Clases: «mayor» = versión x.0.0 o x.y.0 con salto de minor (sin prerelease, sin draft); «menor» = resto de no-prerelease.
Episodio = (token, día UTC); varias releases del mismo token el mismo día cuentan 1. Sólo se mira la fecha y la clase,
no el precio: la regla de decisión (≥ 100 episodios independientes en IS) está en busqueda-continua.md.

Uso: ~/.cache/opentrading_round4/venv/bin/python research/inv9_releases/fetch_releases.py
"""
import json
import os
import pickle
import re
import subprocess
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.environ.get("INV9_DATA", os.path.expanduser("~/.cache/opentrading_inv9/data"))
OUT = os.path.join(DATA, "releases")
os.makedirs(OUT, exist_ok=True)
REPOS = json.load(open(os.path.join(HERE, "repos.json")))
REPOS.pop("ICXUSDT", None)  # sin repo público (Inv #8, a51c778): 47 tokens
ALL = os.path.expanduser("~/.cache/opentrading_round5/allperps_daily.pkl")
VER = re.compile(r"(\d+)\.(\d+)(?:\.(\d+))?")


def fetch(sym, repo):
    p = os.path.join(OUT, f"{sym}.json")
    if os.path.exists(p):
        return json.load(open(p))
    r = subprocess.run(["gh", "api", "--paginate", f"repos/{repo}/releases?per_page=100",
                        "--jq", ".[] | [.tag_name, .name, .published_at, .prerelease, .draft]"],
                       capture_output=True, text=True)
    rows = [json.loads(x) for x in r.stdout.splitlines() if x.strip()]
    if r.returncode:
        print(sym, "error", r.stderr[-200:])
        return []
    json.dump(rows, open(p, "w"))
    return rows


def klass(tag, prev):
    m = VER.search(tag or "")
    if not m:
        return "sin_version", prev
    v = (int(m.group(1)), int(m.group(2)), int(m.group(3) or 0))
    return ("mayor" if v[2] == 0 else "menor"), v


def main():
    D = pickle.load(open(ALL, "rb"))
    first = {s: D["close"][s].first_valid_index() for s in D["close"].columns}
    per, tot = {}, Counter()
    for sym, repo in sorted(REPOS.items()):
        rows = fetch(sym, repo)
        f0 = first.get(sym)
        eps = {}
        for tag, name, pub, pre, draft in rows:
            if draft or pre or not pub:
                continue
            day = pub[:10]
            k, _ = klass(tag, None)
            seg = "IS" if "2020-01-01" <= day <= "2026-05-31" else ("OOS" if "2026-06-01" <= day <= "2026-10-31" else None)
            if seg is None:
                continue
            live = f0 is not None and str(f0)[:10] <= day
            key = (day, seg)
            best = eps.get(key)
            rank = {"mayor": 2, "menor": 1, "sin_version": 0}
            if live and (best is None or rank[k] > rank[best]):
                eps[key] = k
        c = Counter((seg, k) for (_, seg), k in eps.items())
        per[sym] = {"releases": len(rows), **{f"{a}_{b}": n for (a, b), n in c.items()}}
        tot.update(c)
        print(sym, repo, per[sym], flush=True)
    yrs = Counter()
    for sym in per:
        for tag, name, pub, pre, draft in json.load(open(os.path.join(OUT, f"{sym}.json"))) if os.path.exists(
                os.path.join(OUT, f"{sym}.json")) else []:
            if not (draft or pre) and pub and pub[:10] <= "2026-05-31" and klass(tag, None)[0] == "mayor":
                yrs[pub[:4]] += 1
    res = {"total": {f"{a}_{b}": n for (a, b), n in tot.items()}, "mayor_por_anio_sin_filtro_perp": dict(sorted(yrs.items())),
           "por_token": per}
    json.dump(res, open(os.path.join(HERE, "out_count.json"), "w"), indent=1, ensure_ascii=False)
    print(json.dumps(res["total"]), json.dumps(res["mayor_por_anio_sin_filtro_perp"]))


if __name__ == "__main__":
    main()
