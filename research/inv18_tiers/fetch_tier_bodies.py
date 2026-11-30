"""Inv #18 conteo (sin precios): cuerpos de los avisos del catálogo 49 del CMS de Binance sobre niveles de margen /
apalancamiento de futuros USDT-M. Entrada: cms49.json de Inv #6. Salida: data/tier_bodies.json."""
import json, os, re, time, urllib.request, urllib.error, sys
sys.path.insert(0, '/Users/gaston/.cache/opentrading_inv6/wt/research/inv6_margin')
SRC = '/Users/gaston/.cache/opentrading_inv6/wt/research/inv6_margin/data/cms49.json'
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data'); os.makedirs(OUT, exist_ok=True)
H = {'User-Agent': 'Mozilla/5.0'}
URL = 'https://www.binance.com/bapi/composite/v1/public/cms/article/detail/query?articleCode={c}'
PAT = re.compile(r'leverage|margin tier', re.I)
FUT = re.compile(r'futures|usd|perpetual|contract', re.I)
arts = [a for a in json.load(open(SRC)) if PAT.search(a['title']) and FUT.search(a['title'])]
path = os.path.join(OUT, 'tier_bodies.json')
done = json.load(open(path)) if os.path.exists(path) else {}

def text(body):
    out = []
    def walk(n):
        if isinstance(n, dict):
            if n.get('node') == 'text': out.append(n.get('text', ''))
            for v in n.values(): walk(v)
        elif isinstance(n, list):
            for v in n: walk(v)
    try:
        walk(json.loads(body)); return ' | '.join(t.strip() for t in out if t.strip())
    except Exception:
        return ' | '.join(t.strip() for t in re.split(r'<[^>]+>', body or '') if t.strip())

print('avisos:', len(arts), flush=True)
for a in arts:
    if a['code'] in done: continue
    wait = 3
    for _ in range(8):
        try:
            d = json.load(urllib.request.urlopen(urllib.request.Request(URL.format(c=a['code']), headers=H), timeout=30))['data']
            done[a['code']] = dict(title=a['title'], releaseDate=a['releaseDate'], text=text(d.get('body') or '')); break
        except urllib.error.HTTPError as e:
            if e.code != 429:
                done[a['code']] = dict(title=a['title'], releaseDate=a['releaseDate'], text='', error=e.code); break
        except Exception: pass
        time.sleep(wait); wait = min(wait * 2, 60)
    json.dump(done, open(path, 'w')); time.sleep(0.5)
print('listo', len(done))
