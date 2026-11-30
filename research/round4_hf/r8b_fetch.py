"""Ronda 8B (familia 35): velas de 1 h de USDJPY (BID) de Dukascopy, 2020-01 → hoy. @quant.
Archivo mensual datafeed/USDJPY/AAAA/MM(0-11)/BID_candles_hour_1.bi5 (LZMA, registros >5if: seg desde inicio de mes, open, close, low, high, vol; precio ×1000).
Salida: ~/.cache/opentrading_round4/r8a/usdjpy_1h.parquet (UTC, solo horas con volumen > 0).
"""
import lzma, os, struct, time, urllib.request
import pandas as pd
C = os.path.expanduser("~/.cache/opentrading_round4/r8a")
rows = []
for m in pd.period_range("2020-01", pd.Timestamp.now().strftime("%Y-%m"), freq="M"):
    u = "https://datafeed.dukascopy.com/datafeed/USDJPY/%d/%02d/BID_candles_hour_1.bi5" % (m.year, m.month - 1)
    b = b""
    for a in range(8):  # Dukascopy corta pedidos seguidos: 7 meses fallaron con 4 intentos
        try:
            b = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read(); break
        except Exception:
            time.sleep(2 + 3 * a)
    if not b:
        print("sin datos", m); continue
    raw = lzma.decompress(b)
    t0 = m.start_time
    for i in range(len(raw) // 24):
        s, o, c, lo, hi, v = struct.unpack(">5if", raw[i * 24:(i + 1) * 24])
        if v > 0:
            rows.append((t0 + pd.Timedelta(seconds=s), o / 1000, hi / 1000, lo / 1000, c / 1000, v))
    time.sleep(1.0)
df = pd.DataFrame(rows, columns=["t", "open", "high", "low", "close", "vol"]).set_index("t").sort_index()
df.to_parquet(os.path.join(C, "usdjpy_1h.parquet"))
print(len(df), df.index[0], df.index[-1])
