"""Inv #6 datos, paso 3: de data/bodies.json saca, por aviso, la hora efectiva y la tabla Cross/Portfolio Margin
(activo, ratio antes, ratio después). Recorte = después < antes. Sin precios. Salida: data/events.json y un resumen.
Se omiten (y se cuentan): avisos sin tabla legible, avisos que solo suben ratios, avisos que también deslistan (7V)."""
import datetime as dt
import json
import os
import re

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
B = json.load(open(os.path.join(OUT, 'bodies.json')))
PCT = re.compile(r'^(\d{1,3}(?:\.\d+)?)\s*%$')
ASSET = re.compile(r'^[0-9A-Z]{2,15}$')


def eff_time(txt, rel):
    m = re.search(r'(\d{4}-\d{2}-\d{2})\s+(\d{2}:\d{2})\s*\(UTC\)', txt)
    if m:
        return int(dt.datetime.fromisoformat(f'{m.group(1)}T{m.group(2)}').replace(tzinfo=dt.UTC).timestamp() * 1000)
    return None


def table(txt):
    """Tripletas activo | x% | y% en el tramo previo a la tabla de PM Pro o a las notas."""
    seg = re.split(r'Asset \(PM Pro\)|Please Note|Tiered Collateral Ratio', txt.split('Collateral Ratio (After)', 1)[-1])[0] \
        if 'Collateral Ratio (After)' in txt else txt
    tok = [t.strip().replace('&nbsp;', '') for t in seg.split('|')]
    tok = [t for t in tok if t]
    rows = []
    for i in range(len(tok) - 2):
        a, b, c = tok[i], tok[i + 1], tok[i + 2]
        if ASSET.match(a) and PCT.match(b) and PCT.match(c):
            rows.append((a, float(PCT.match(b).group(1)), float(PCT.match(c).group(1))))
    return rows


ev, skip = [], {'sin_tabla': 0, 'solo_suben': 0, 'deslista': 0, 'sin_hora': 0}
for code, a in B.items():
    t, txt = a['title'], a.get('text', '')
    if 'delist' in (t + txt).lower():
        skip['deslista'] += 1
        continue
    rows = table(txt)
    if not rows:
        skip['sin_tabla'] += 1
        continue
    cuts = sorted({r[0] for r in rows if r[2] < r[1]})
    if not cuts:
        skip['solo_suben'] += 1
        continue
    te = eff_time(txt, a['releaseDate'])
    if te is None:
        skip['sin_hora'] += 1
    ev.append(dict(code=code, title=t, ts=a['releaseDate'], eff=te, assets=cuts, syms=[c + 'USDT' for c in cuts],
                   rows=rows))
ev.sort(key=lambda e: e['ts'])
json.dump(ev, open(os.path.join(OUT, 'events.json'), 'w'), indent=0)
print(json.dumps(dict(avisos=len(B), eventos_con_recorte=len(ev), omitidos=skip,
                      primero=dt.datetime.fromtimestamp(ev[0]['ts'] / 1000, dt.UTC).isoformat() if ev else None,
                      pares_token=sum(len(e['syms']) for e in ev)), indent=1))
