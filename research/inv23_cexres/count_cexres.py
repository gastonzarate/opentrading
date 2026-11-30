"""Familia Investigación 23 (T-69): reservas de exchanges por token (wallets CEX de DefiLlama).

Conteo de episodios IS antes de listar. Fuente: DefiLlama /protocol/{cex} (gratis), campo
`tokens` = saldo diario en unidades por token en las wallets publicadas por el exchange
(prueba de reservas). Episodio = (token, día) con |z| >= 2 del flujo neto de 7 d (en % del
saldo medio de 90 d) frente a su propia historia de 90 d, separados >= 7 d, con perp USDT-M
de Binance vivo >= 30 d. Se descartan los saltos de 1 día > 40 % del saldo (alta/baja de
direcciones en DefiLlama, no flujo de clientes).
"""
import json, os, sys, time, collections, urllib.request
import pandas as pd

D = os.path.join(os.path.dirname(__file__), "data")
os.makedirs(D, exist_ok=True)
IS_END = pd.Timestamp("2026-05-31")
CEX = ["binance-cex", "okx", "bybit", "bitfinex", "bitget", "kucoin", "gate", "htx", "crypto-com"]
ALIAS = {"WBNB": "BNB", "BTCB": "BTC", "WETH": "ETH", "WTRX": "TRX", "WAVAX": "AVAX", "WMATIC": "MATIC",
         "POL": "MATIC", "WSOL": "SOL", "WFTM": "FTM", "WCRO": "CRO"}
Z, SEP, JUMP, MIN_TOK = 2.0, 7, 0.40, 8


def get(url, path):
    if os.path.exists(path):
        return json.load(open(path))
    for _ in range(3):
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                j = json.load(r)
            json.dump(j, open(path, "w"))
            return j
        except Exception as e:
            print("retry", url, e, file=sys.stderr); time.sleep(2)
    return None


def main():
    units = collections.defaultdict(lambda: collections.defaultdict(float))
    cover = {}
    for c in CEX:
        j = get(f"https://api.llama.fi/protocol/{c}", os.path.join(D, f"p_{c}.json"))
        if not j or not j.get("tokens"):
            print("sin datos:", c); continue
        rows = j["tokens"]
        cover[c] = (pd.Timestamp(rows[0]["date"], unit="s").date(), len(rows))
        for r in rows:
            d = pd.Timestamp(r["date"], unit="s").normalize()
            for s, v in r["tokens"].items():
                units[ALIAS.get(s.upper(), s.upper())][d] += float(v or 0)
    print("exchanges:", cover)
    perps = pd.read_pickle(os.path.expanduser("~/.cache/opentrading_round5/allperps_daily.pkl"))
    c = perps["close"] if isinstance(perps, dict) and "close" in perps else perps
    first = {k: c[k].first_valid_index() for k in c.columns if c[k].first_valid_index() is not None}
    ep, ep_raw, toks, start = [], 0, 0, {}
    for t, s in units.items():
        sym = next((x for x in (t + "USDT", "1000" + t + "USDT") if x in first), None)
        if t == "MATIC":
            sym = "MATICUSDT" if "MATICUSDT" in first else ("POLUSDT" if "POLUSDT" in first else None)
        if sym is None or t in ("USDT", "USDC", "FDUSD", "BUSD", "DAI", "TUSD"):
            continue
        s = pd.Series(s).sort_index().asfreq("D").ffill()
        s = s[s.index <= IS_END]
        if len(s) < 200 or s.iloc[-1] <= 0:
            continue
        toks += 1
        start[t] = max(s.index[0] + pd.Timedelta(days=97), first[sym] + pd.Timedelta(days=30))
        base = s.rolling(90).mean().shift(7)
        jump = (s.diff().abs() / s.shift(1)) > JUMP
        bad = jump.rolling(8).max().fillna(0) > 0          # ventana de 7 d con un salto de etiquetado
        f7 = (s - s.shift(7)) / base
        z = (f7 - f7.rolling(90).mean().shift(7)) / f7.rolling(90).std().shift(7)
        ok = (z.abs() >= Z) & (s.index >= start[t])
        ep_raw += int(ok.sum())
        last = None
        for d in z[ok & ~bad].index:
            if last is None or (d - last).days >= SEP:
                ep.append((t, d, float(z[d]))); last = d
    e = pd.DataFrame(ep, columns=["tok", "date", "z"])
    print(f"tokens con perp y >= 200 d de saldos: {toks}")
    print(f"días |z|>=2 sin filtrar: {ep_raw}; episodios separados >= {SEP} d sin saltos de etiquetado: {len(e)}")
    print("por año:", e.groupby(e.date.dt.year).size().to_dict())
    print("entradas (z>0):", int((e.z > 0).sum()), "salidas (z<0):", int((e.z < 0).sum()))
    print("días distintos:", e.date.nunique(), " tokens distintos:", e.tok.nunique())
    print("top tokens:", e.tok.value_counts().head(12).to_dict())
    weeks = pd.date_range("2022-01-03", IS_END, freq="W-MON")
    n = pd.Series([sum(1 for d in start.values() if d <= w) for w in weeks], index=weeks)
    good = n[n >= MIN_TOK]
    print(f"semanas IS con >= {MIN_TOK} tokens: {len(good)} (desde {good.index[0].date() if len(good) else '-'}),"
          f" mediana {int(good.median()) if len(good) else 0} tokens")
    e.to_csv(os.path.join(D, "episodes_is.csv"), index=False)


if __name__ == "__main__":
    main()
