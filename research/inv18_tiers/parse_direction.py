"""Inv familia 18: dirección de cada cambio de tramos por (aviso, símbolo).
Celdas separadas por ' | '; cada fila = tramo antes (lev, posición, MMR) o 'N/A', luego tramo después.
Endurece = para todo apalancamiento L el nocional máximo con lev >= L después <= antes (y alguno <).
afecta = el texto dice que las posiciones abiertas antes SÍ se ven afectadas (flujo forzado)."""
import json, re, datetime as dt, collections
d = json.load(open('data/tier_bodies.json'))
IS = dt.datetime(2026, 6, 1)
LEV = re.compile(r'^(\d+)(?:\s*-\s*(\d+))?x$')
POS = re.compile(r'≤\s*([\d,]+)')

def caps(items):
    out = {}
    for it in items:
        if it is None: continue
        lev, hi = it
        out[lev] = max(out.get(lev, 0), hi)
    return out

def parse_section(cells):
    items, i = [], 0
    while i < len(cells):
        c = cells[i].strip()
        if c == 'N/A':
            items.append(None); i += 1; continue
        m = LEV.match(c)
        if m and i + 1 < len(cells):
            p = POS.search(cells[i + 1].replace('&lt;', '<'))
            if p:
                items.append((int(m.group(2) or m.group(1)), int(p.group(1).replace(',', ''))))
                i += 3; continue
        i += 1
    return caps(items[0::2]), caps(items[1::2])

def direction(b, a):
    if not b or not a: return 'nd'
    levs = sorted(set(b) | set(a))
    cb = {L: max([v for k, v in b.items() if k >= L] or [0]) for L in levs}
    ca = {L: max([v for k, v in a.items() if k >= L] or [0]) for L in levs}
    le = all(ca[L] <= cb[L] for L in levs); ge = all(ca[L] >= cb[L] for L in levs)
    if le and not ge: return 'endurece'
    if ge and not le: return 'afloja'
    return 'igual' if le and ge else 'mixto'

rows = []
for c, art in d.items():
    t = dt.datetime.utcfromtimestamp(art['releaseDate'] / 1e3)
    txt = art['text']
    low = txt.lower()
    afecta = bool(re.search(r'existing positions[^|]*\|?\s*(opened before[^|]*\|\s*)?will be affected', low)) and 'will | not | be affected' not in low and 'will not be affected' not in low
    parts = re.split(r'\|\s*([A-Z0-9]{2,15}USDT)(?:\s*\(USDⓈ-M Perpetual Contract\))?\s*\|', txt)
    secs = list(zip(parts[1::2], parts[2::2]))
    if not secs:
        syms = set(re.findall(r'\b([A-Z0-9]{2,15}USDT)\b', art['title'] + ' ' + txt)) - {'USDT'}
        if len(syms) == 1:
            secs = [(syms.pop(), txt)]
    for sym, body in secs:
        b, a = parse_section(body.split(' | '))
        rows.append((t, sym, direction(b, a), afecta))
json.dump([(r[0].isoformat(), r[1], r[2], r[3]) for r in rows], open('data/tier_directions.json', 'w'))
for lab, sel in [('IS', lambda r: r[0] < IS), ('OOS', lambda r: r[0] >= IS)]:
    rs = [r for r in rows if sel(r)]
    cnt = collections.Counter((r[2], r[3]) for r in rs)
    print(lab, len(rs), dict(cnt))
    for want in [('endurece', True), ('endurece', None)]:
        ep = {(r[0].date(), r[1]) for r in rs if r[2] == want[0] and (want[1] is None or r[3] == want[1])}
        days = {e[0] for e in ep}
        print('  ', want, 'episodios', len(ep), 'días', len(days), sorted(collections.Counter(e[0].year for e in ep).items()))
