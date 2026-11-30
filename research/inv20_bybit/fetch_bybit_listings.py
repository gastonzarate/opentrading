"""Inv familia 20: baja los avisos 'new_crypto' de Bybit (API pública v5) a cache."""
import json, time, pathlib, urllib.request
OUT = pathlib.Path.home() / ".cache/opentrading_inv18/bybit_newcrypto.json"
rows, page = [], 1
while True:
    url = f"https://api.bybit.com/v5/announcements/index?locale=en-US&type=new_crypto&limit=50&page={page}"
    d = json.load(urllib.request.urlopen(url, timeout=30))
    lst = d["result"]["list"]
    if not lst:
        break
    rows += lst
    page += 1
    time.sleep(0.3)
OUT.write_text(json.dumps(rows))
print(len(rows), "avisos; total API", d["result"].get("total"))
