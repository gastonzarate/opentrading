"""Inv #7 datos, paso 3: klines 1 h y funding USDT-M de data.binance.vision para cada token con propuesta aprobada de data/events.json,
todos los meses de t0 − 181 días (placebo) a t0 + 12 días, más BTCUSDT completo (pata de cobertura de C2).
El mes en curso no tiene zip mensual: se bajan los diarios. Salida: data/k/*.csv y data/PRICES_DONE."""
import concurrent.futures as cf
import datetime as dt
import io
import json
import os
import urllib.request
import zipfile

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
K = os.path.join(OUT, 'k')
os.makedirs(K, exist_ok=True)
H = {'User-Agent': 'Mozilla/5.0'}
BASE = 'https://data.binance.vision/data/futures/um'
ev = json.load(open(os.path.join(OUT, 'events.json')))
today = dt.date.today()
jobs = set()


def months(a, b):
    y, m = a.year, a.month
    while (y, m) <= (b.year, b.month):
        yield y, m
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


for e in ev:
    t0 = dt.datetime.fromtimestamp(e['ts'] / 1000, dt.UTC).date()
    for s in e['syms']:
        for y, m in months(t0 - dt.timedelta(days=181), min(t0 + dt.timedelta(days=12), today)):
            jobs.add((s, y, m))
first = min(dt.datetime.fromtimestamp(e['ts'] / 1000, dt.UTC).date() for e in ev)
for y, m in months(first - dt.timedelta(days=220), today):
    jobs.add(('BTCUSDT', y, m))


def get(url, fn):
    if os.path.exists(fn):
        return
    try:
        z = zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=60).read()))
        open(fn, 'wb').write(z.read(z.namelist()[0]))
    except Exception:
        pass


def one(j):
    s, y, m = j
    if (y, m) == (today.year, today.month):
        for d in range(1, today.day):
            ds = f'{y}-{m:02d}-{d:02d}'
            get(f'{BASE}/daily/klines/{s}/1h/{s}-1h-{ds}.zip', f'{K}/k_{s}_{y}{m:02d}{d:02d}.csv')
        get(f'{BASE}/monthly/fundingRate/{s}/{s}-fundingRate-{y}-{m:02d}.zip', f'{K}/f_{s}_{y}{m:02d}.csv')
        return
    get(f'{BASE}/monthly/klines/{s}/1h/{s}-1h-{y}-{m:02d}.zip', f'{K}/k_{s}_{y}{m:02d}.csv')
    get(f'{BASE}/monthly/fundingRate/{s}/{s}-fundingRate-{y}-{m:02d}.zip', f'{K}/f_{s}_{y}{m:02d}.csv')


print('jobs', len(jobs), 'símbolos', len({j[0] for j in jobs}), flush=True)
with cf.ThreadPoolExecutor(12) as ex:
    list(ex.map(one, sorted(jobs)))
print('archivos', len(os.listdir(K)), flush=True)
open(os.path.join(OUT, 'PRICES_DONE'), 'w').write('ok')
