"""Inv #8 datos: clon sin blobs ni árboles (--filter=tree:0) de cada repo de repos.json y, por repo, la lista de
«aterrizajes» en la rama por default: commits de la cadena first-parent con su committer date y los autores de los commits
que cada aterrizaje trae (BFS por los padres no primeros). Así un commit antedatado en una rama cuenta en la fecha en que entró
a la rama por default, no en la que trae. Salida: $INV8_DATA/land/<SYM>.json [[ts, n_commits, [autores]]...] y LAND_DONE."""
import concurrent.futures as cf
import json
import os
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.environ.get("INV8_DATA", os.path.expanduser("~/.cache/opentrading_inv8/data"))
G, L = os.path.join(DATA, "git"), os.path.join(DATA, "land")
os.makedirs(G, exist_ok=True)
os.makedirs(L, exist_ok=True)
REPOS = json.load(open(os.path.join(HERE, "repos.json")))


def one(item):
    sym, repo = item
    out = os.path.join(L, f"{sym}.json")
    if os.path.exists(out):
        return sym, "ya"
    d = os.path.join(G, repo.replace("/", "__") + ".git")
    if not os.path.exists(d):
        r = subprocess.run(["git", "clone", "-q", "--bare", "--filter=tree:0", f"https://github.com/{repo}.git", d],
                           capture_output=True, text=True)
        if r.returncode:
            return sym, "clone falló: " + r.stderr[-200:]
    log = subprocess.run(["git", "-C", d, "log", "HEAD", "--format=%H %P\x1f%ct\x1f%ae"], capture_output=True,
                         text=True, errors="replace").stdout
    par, ts, au = {}, {}, {}
    for line in log.splitlines():
        hp, t, a = line.split("\x1f")
        h, *p = hp.split()
        par[h], ts[h], au[h] = p, int(t), a.lower()
    fp = subprocess.run(["git", "-C", d, "rev-list", "--first-parent", "--reverse", "HEAD"], capture_output=True,
                        text=True).stdout.split()
    seen, res = set(fp), []
    for h in fp:
        brought, stack = [h], list(par[h][1:])
        while stack:
            c = stack.pop()
            if c in seen or c not in par:
                continue
            seen.add(c)
            brought.append(c)
            stack.extend(par[c])
        res.append([ts[h], len(brought), sorted({au[c] for c in brought})])
    json.dump(res, open(out, "w"))
    return sym, f"{len(fp)} aterrizajes, {len(par)} commits"


with cf.ThreadPoolExecutor(6) as ex:
    for s, msg in ex.map(one, sorted(REPOS.items())):
        print(s, msg, flush=True)
open(os.path.join(DATA, "LAND_DONE"), "w").write("ok")
