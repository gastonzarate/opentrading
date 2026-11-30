"""Inv #6 datos, paso 2: cuerpo en texto de cada aviso del catálogo 49 con «collateral» en el título (bapi cms detail).
Guarda el texto plano (nodos de texto separados por « | »); el parseo de la tabla antes/después y de la hora efectiva
lo hace run_collateral.py. Reanuda: salta los ya bajados. Salida: data/bodies.json y data/BODIES_DONE."""
import json, os, re, time, urllib.request, urllib.error

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
H = {'User-Agent': 'Mozilla/5.0'}
URL = 'https://www.binance.com/bapi/composite/v1/public/cms/article/detail/query?articleCode={c}'
arts = [a for a in json.load(open(os.path.join(OUT, 'cms49.json'))) if 'collateral' in a['title'].lower()]
path = os.path.join(OUT, 'bodies.json')
done = json.load(open(path)) if os.path.exists(path) else {}


def text(body):
    out = []

    def walk(n):
        if isinstance(n, dict):
            if n.get('node') == 'text':
                out.append(n.get('text', ''))
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)
    try:
        walk(json.loads(body))
        return ' | '.join(t.strip() for t in out if t.strip())
    except Exception:
        return ' | '.join(t.strip() for t in re.split(r'<[^>]+>', body or '') if t.strip())


print('avisos con collateral en el título:', len(arts), flush=True)
for a in arts:
    if a['code'] in done:
        continue
    wait = 5
    for _ in range(10):
        try:
            d = json.load(urllib.request.urlopen(urllib.request.Request(URL.format(c=a['code']), headers=H), timeout=30))['data']
            done[a['code']] = dict(title=a['title'], releaseDate=a['releaseDate'], text=text(d.get('body') or ''))
            break
        except urllib.error.HTTPError as e:
            if e.code != 429:
                done[a['code']] = dict(title=a['title'], releaseDate=a['releaseDate'], text='', error=e.code)
                break
        except Exception:
            pass
        time.sleep(wait)
        wait = min(wait * 2, 120)
    json.dump(done, open(path, 'w'))
    print(len(done), a['title'][:90], flush=True)
    time.sleep(2)
open(os.path.join(OUT, 'BODIES_DONE'), 'w').write(str(len(done)))
