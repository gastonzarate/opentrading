"""7W: catálogo 48 de anuncios de Binance («New Cryptocurrency Listing»), todas las páginas, con reintentos ante 429."""
import json, os, urllib.request, time
H = {'User-Agent': 'Mozilla/5.0'}
out, p = [], 1
while True:
    u = f"https://www.binance.com/bapi/composite/v1/public/cms/article/list/query?type=1&catalogId=48&pageNo={p}&pageSize=50"
    d = None
    for k in range(8):
        try:
            d = json.load(urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=30))['data']['catalogs'][0]; break
        except Exception:
            time.sleep(5 + 10 * k)
    if d is None or not d['articles']:
        break
    out += d['articles']; print(p, len(out), flush=True)
    if len(out) >= d['total']:
        break
    p += 1; time.sleep(2)
json.dump(out, open(os.path.expanduser('~/.cache/opentrading_round4/r7w/binance_listing_articles.json'), 'w'), ensure_ascii=False)
print('done', len(out))
