"""7V datos: anuncios del catálogo 161 (delist_articles.json, bapi cms) + fapi exchangeInfo (deliveryDate de los perps SETTLING)
para asignar símbolos a los títulos «Multiple»; klines 1 h y funding de data.binance.vision."""
import json, urllib.request, re, os, io, zipfile, datetime, concurrent.futures as cf
H = {'User-Agent': 'Mozilla/5.0'}
arts = json.load(open('delist_articles.json'))
x = json.load(open('exinfo.json'))
settl = {s['symbol']: s['deliveryDate'] for s in x['symbols'] if s.get('contractType') == 'PERPETUAL' and s['quoteAsset'] == 'USDT' and s['status'] == 'SETTLING'}
day = lambda ms: datetime.datetime.fromtimestamp(ms / 1000, datetime.UTC).date()
ev = []
for a in arts:
    t = a['title']
    isfut = 'Futures' in t and 'Delist' in t and 'COIN-M' not in t.replace('USDⓈ-M and COIN-M', 'USDⓈ-M')
    isspot = ('Futures' not in t) and ('Will Delist' in t)
    if not (isfut or isspot):
        continue
    if isfut:
        syms = sorted(set(re.findall(r'\b([0-9A-Z]{2,15}USDT)\b', t)))
        if not syms:
            ds = {datetime.date.fromisoformat(d) for d in re.findall(r'(\d{4}-\d{2}-\d{2})', t)}
            syms = sorted(s for s, dd in settl.items() if day(dd) in ds and dd > a['releaseDate'])
            if not ds and 'Multiple' in t:  # sin fecha en el título: perps que liquidan en los 10 días siguientes
                syms = sorted(s for s, dd in settl.items() if 0 < dd - a['releaseDate'] < 10 * 86400000)
        if not syms and 'BUSD' not in t and 'Coin-Margined' not in t:  # títulos 2022: «Delist USDT-Margined BLZ Perpetual»
            m = re.search(r'Delist (.+?)(?: USDT-Margined| Perpetual| Margin| Contract)', t.replace('Delist USDT-Margined ', 'Delist '))
            stop = {'AND', 'USDT', 'USDⓈ', 'M'}
            syms = [tok + 'USDT' for tok in re.findall(r'[0-9A-Z]{2,12}', m.group(1)) if tok not in stop] if m else []
    else:
        m = re.search(r'Delist (.+?) on', t)
        syms = [tok + 'USDT' for tok in re.findall(r'[0-9A-Z]{2,12}', m.group(1))] if m else []
    ev.append(dict(kind='fut' if isfut else 'spot', ts=a['releaseDate'], title=t, syms=syms))
json.dump(ev, open('events.json', 'w'), indent=0)
print('events', len(ev), 'fut sin símbolos', sum(1 for e in ev if e['kind'] == 'fut' and not e['syms']), flush=True)
os.makedirs('k', exist_ok=True)
jobs = set()
for e in ev:
    if e['ts'] < 1609459200000:
        continue
    t0 = datetime.datetime.fromtimestamp(e['ts'] / 1000, datetime.UTC)
    for s in e['syms']:
        for d in (0, 12):
            m = t0 + datetime.timedelta(days=d)
            jobs.add((s, m.year, m.month))
        for d in range(7, 181, 30):  # meses del placebo (corrimientos hacia atrás)
            m = t0 - datetime.timedelta(days=d)
            jobs.add((s, m.year, m.month))
        m = t0 - datetime.timedelta(days=181); jobs.add((s, m.year, m.month))
def one(j):
    s, y, mo = j
    for typ, url in [('k', f'https://data.binance.vision/data/futures/um/monthly/klines/{s}/1h/{s}-1h-{y}-{mo:02d}.zip'),
                     ('f', f'https://data.binance.vision/data/futures/um/monthly/fundingRate/{s}/{s}-fundingRate-{y}-{mo:02d}.zip')]:
        fn = f'k/{typ}_{s}_{y}{mo:02d}.csv'
        if os.path.exists(fn):
            continue
        try:
            z = zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=30).read()))
            open(fn, 'wb').write(z.read(z.namelist()[0]))
        except Exception:
            pass
print('jobs', len(jobs), flush=True)
with cf.ThreadPoolExecutor(12) as ex:
    list(ex.map(one, sorted(jobs)))
open('FETCH_DONE', 'w').write('ok')
