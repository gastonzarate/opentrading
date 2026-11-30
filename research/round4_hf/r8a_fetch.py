"""Ronda 8A (familia 34): 8-K de Strategy (MSTR, CIK 1050446) desde EDGAR. @quant.
Baja submissions + documento principal de cada 8-K desde 2020-08-01 y marca los que reportan compra de BTC.
Salida: ~/.cache/opentrading_round4/r8a/mstr_8k.csv (accession, accepted_utc, items, buy, btc_acq).
"""
import json, os, re, time, urllib.request
import pandas as pd
C = os.path.expanduser("~/.cache/opentrading_round4/r8a")
UA = {"User-Agent": "opentrading research gaston@example.com"}
def get(u):
    for a in range(4):
        try:
            return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30).read().decode("utf-8", "ignore")
        except Exception:
            time.sleep(1 + a)
    return ""
def parse_acq(t):
    m = re.search(r"(?:acquired|purchased) (?:an aggregate of )?(?:approximately )?([\d,]+) bitcoins?", t, re.I)
    if m:
        return int(m.group(1).replace(",", ""))
    m = re.search(r"BTC (?:Acquired|Purchased)", t)
    if m:
        u = t[m.end():m.end() + 1500]
        hs = [h.end() for h in re.finditer(r"Average Purchase Price(?: \(\d\))?", u)]
        if len(hs) >= 2:
            tok = re.search(r"(-|[\d,]{1,9})(?=\s)", u[hs[1]:])
            if tok and tok.group(1) != "-":
                return int(tok.group(1).replace(",", ""))
    return 0
rows = []
for f in ("sub.json", "sub1.json"):
    d = json.load(open(os.path.join(C, f)))
    r = d["filings"]["recent"] if "filings" in d else d
    for i, fm in enumerate(r["form"]):
        if fm == "8-K" and r["filingDate"][i] >= "2020-08-01":
            rows.append(dict(acc=r["accessionNumber"][i], accepted=r["acceptanceDateTime"][i], items=r["items"][i], doc=r["primaryDocument"][i]))
out = []
for x in rows:
    p = os.path.join(C, x["acc"] + ".htm")
    if not os.path.exists(p):
        u = "https://www.sec.gov/Archives/edgar/data/1050446/%s/%s" % (x["acc"].replace("-", ""), x["doc"])
        open(p, "w").write(get(u)); time.sleep(0.15)
    t = re.sub(r"<[^>]+>", " ", open(p).read()); t = re.sub(r"&#160;|&nbsp;|\s+", " ", t)
    x["btc_acq"] = parse_acq(t)
    x["buy"] = x["btc_acq"] > 0
    out.append(x)
df = pd.DataFrame(out)
df["accepted_utc"] = pd.to_datetime(df["accepted"].str.replace("Z", ""))
df.drop(columns=["accepted"]).sort_values("accepted_utc").to_csv(os.path.join(C, "mstr_8k.csv"), index=False)
print(len(df), df["buy"].sum())
