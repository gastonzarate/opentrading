"""Inv #6 datos, paso 1: lista completa del catálogo 49 («Latest Binance News») del CMS público de Binance (bapi), con hora
exacta de publicación. Solo títulos y fechas: no se mira ningún precio. Reintenta con espera creciente ante 429.
Salida: data/cms49.json y data/FETCH49_DONE."""
import json, os, time, urllib.request, urllib.error

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
os.makedirs(OUT, exist_ok=True)
H = {'User-Agent': 'Mozilla/5.0'}
URL = 'https://www.binance.com/bapi/composite/v1/public/cms/article/list/query?type=1&catalogId=49&pageNo={p}&pageSize=50'
path = os.path.join(OUT, 'cms49.json')
arts = {a['code']: a for a in json.load(open(path))} if os.path.exists(path) else {}


def get(p):
    wait = 5
    for _ in range(12):
        try:
            r = urllib.request.urlopen(urllib.request.Request(URL.format(p=p), headers=H), timeout=30)
            return json.load(r)['data']['catalogs'][0]
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
        except Exception:
            pass
        time.sleep(wait)
        wait = min(wait * 2, 120)
    raise RuntimeError(f'página {p} falló')


p = 1
while True:
    c = get(p)
    got = c.get('articles') or []
    for a in got:
        arts[a['code']] = dict(code=a['code'], title=a['title'], releaseDate=a['releaseDate'])
    print(p, len(got), len(arts), flush=True)
    json.dump(sorted(arts.values(), key=lambda a: a['releaseDate']), open(path, 'w'))
    if len(got) < 50:
        break
    p += 1
    time.sleep(3)
open(os.path.join(OUT, 'FETCH49_DONE'), 'w').write(str(len(arts)))
