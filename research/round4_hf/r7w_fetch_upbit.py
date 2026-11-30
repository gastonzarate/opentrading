"""7W: avisos de la categoría «거래» de Upbit (api-manager.upbit.com), todas las páginas, con reintentos ante 429."""
import json, os, urllib.request, time
H = {'User-Agent': 'Mozilla/5.0'}
out, p = [], 1
while True:
    u = f"https://api-manager.upbit.com/api/v1/announcements?os=web&page={p}&per_page=20&category=trade"
    for k in range(6):
        try:
            d = json.load(urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=30))['data']; break
        except Exception:
            time.sleep(2 + 3 * k)
    out += d['notices']
    if p >= d['total_pages']:
        break
    print(p, len(out), flush=True); p += 1; time.sleep(0.4)
json.dump(out, open(os.path.expanduser('~/.cache/opentrading_round4/r7w/upbit_trade_notices.json'), 'w'), ensure_ascii=False)
print(len(out))
