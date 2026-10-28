<<<<<<<< HEAD:research/round3/tests/K2-09.py
"""K2-09 — Exchange Wallet "Cold-to-Hot" Reshuffle Timing. PROXY heurístico cold/hot (etiquetas dawsbot sin Binance; solo ETH nativo directo).
========
"""K2-09 — Reaprovisionamiento cold→hot de wallets de exchanges. DATA-GATED (apoyo a T5): ver attempts."""
# RÉPLICA no oficial (T3 / apoyo a T5): el veredicto oficial de esta hipótesis es de otro tester (ver results/extra/*_T3-replica.json).
# Re-correr este script escribiría results/<ID>.json (oficial); no hacerlo sin cambiar el destino.
import _t3 as t
>>>>>>>> d23ec35:research/round3/tests/extra/K2-09_T3-replica.py

Ficha: docs/research/round3/k2-timing-metadata.md §K2-09.
Datos: BigQuery crypto_ethereum.transactions (2023-01 -> hoy), 345 direcciones de exchanges de dawsbot/eth-labels (Coinbase, Kraken, OKX, Bitfinex,
KuCoin, Gemini, Bitstamp; el repo ya no trae Binance), UNA sola consulta de 237 GB (cupo 250 GB cedido por el TL), agregada en SQL por
(día, origen, destino) con 'EXT' para direcciones no etiquetadas. Solo ETH nativo directo (sin internal transfers ni tokens).
Sesgo de universo: etiquetas ACTUALES, no point-in-time.
Clasificación cold/hot (heurística, sin etiqueta oficial), causal: en cada día, por dirección, nº de tx salientes a EXT en los 90 d previos (retiros a
usuarios): tercil alto = HOT, tercil bajo (con actividad) = COLD, dentro de la misma etiqueta de exchange. Reshuffle = transferencias etiquetadas
COLD -> HOT del mismo exchange.
Diseño fijado ANTES de mirar resultados:
- Señal: ln(1 + ETH cold->hot del día) -> z causal 90 d, publicada al cierre del día (índice d+1d).
- Hipótesis: reaprovisionamiento => alta demanda de retiros/volatilidad esperada => MAYOR movimiento absoluto fwd de BTC (expected_sign=+1),
  horizontes 1D/3D/7D (primaria 3D); IC parcial controlando rv Y vol realizada pasada (descartar co-movimiento con la vol actual).
- Variantes: volumen interno total (cualquier dirección entre etiquetadas); nº de transferencias >=100 ETH cold->hot; ETH como objetivo.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import db_dtypes  # noqa: E402,F401  (necesario para leer el parquet cacheado con fechas de BigQuery)
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from _t2util import abs_proxy  # noqa: E402

from harness import battery, verdict  # noqa: E402
from harness.data import bigquery, binance  # noqa: E402

ID, TITLE = "K2-09", "Exchange Cold-to-Hot Reshuffle Timing [PROXY heurístico cold/hot]"
LABELS = "https://raw.githubusercontent.com/dawsbot/eth-labels/v1/data/csv/accounts.csv"
d = pd.read_csv(LABELS)
e = d[(d.chainId == 1) & d.label.str.contains("binance|coinbase|kraken|okx|bitfinex|kucoin|gemini|bitstamp", case=False, na=False)
      & ~d.label.str.contains("exploit|charity", na=False)].copy()
e["address"] = e.address.str.lower()
ex = e.drop_duplicates("address").set_index("address")["label"].str.lower()  # L (SQL) se arma con e completo: no cambiar para reusar la caché
L = ",".join(f"'{a}'" for a in e.address)
SQL = f"""WITH t AS (
  SELECT DATE(block_timestamp) AS d,
         IF(from_address IN ({L}), from_address, 'EXT') AS src,
         IF(to_address IN ({L}), to_address, 'EXT') AS dst,
         CAST(value AS FLOAT64)/1e18 AS eth
  FROM `bigquery-public-data.crypto_ethereum.transactions`
  WHERE block_timestamp >= '2023-01-01' AND (from_address IN ({L}) OR to_address IN ({L})) AND value > 0)
SELECT d, src, dst, COUNT(*) AS n, SUM(eth) AS eth, MAX(eth) AS mx FROM t GROUP BY d, src, dst"""
df = bigquery.query(SQL, tester="T2-for-T5", hid="K2-09", max_gb=250, note="K2-09 exchange flows transactions 2023-01+")
df["d"] = pd.to_datetime(df["d"], utc=True).dt.as_unit("ns")
days = pd.date_range(df["d"].min(), df["d"].max(), freq="D")

# actividad saliente a EXT por dirección y día
out_ext = df[(df.dst == "EXT") & (df.src != "EXT")].pivot_table(index="d", columns="src", values="n", aggfunc="sum").reindex(days).fillna(0)
act90 = out_ext.rolling(90, min_periods=30).sum().shift(1)  # solo días previos
fam = ex.reindex(act90.columns).str.split().str[0].str.replace("-.*", "", regex=True)
role = pd.DataFrame(index=act90.index, columns=act90.columns, dtype=object)
for f_, cols in fam.groupby(fam).groups.items():
    cols = list(cols)
    sub = act90[cols]
    r = sub.rank(axis=1, pct=True)
    active = sub > 0
    role[cols] = np.where(r >= 2 / 3, "HOT", np.where((r <= 1 / 3) & active, "COLD", "MID"))

internal = df[(df.src != "EXT") & (df.dst != "EXT") & (df.src != df.dst)].copy()
internal["fam_s"] = internal["src"].map(fam)
internal["fam_d"] = internal["dst"].map(fam)
internal = internal[internal.fam_s == internal.fam_d]
internal["role_s"] = [role.at[dd, s] if dd in role.index and s in role.columns else "MID" for dd, s in zip(internal["d"], internal["src"])]
internal["role_d"] = [role.at[dd, s] if dd in role.index and s in role.columns else "MID" for dd, s in zip(internal["d"], internal["dst"])]
c2h = internal[(internal.role_s == "COLD") & (internal.role_d == "HOT")]
eth_c2h = c2h.groupby("d")["eth"].sum().reindex(days).fillna(0)
n_big = c2h[c2h["mx"] >= 100].groupby("d")["n"].sum().reindex(days).fillna(0)
tot_int = internal.groupby("d")["eth"].sum().reindex(days).fillna(0)


def zs(x):
    s = np.log1p(x)
    z = (s - s.rolling(90).mean()) / s.rolling(90).std()
    z.index = z.index + pd.Timedelta("1D")
    return z.dropna()


pb = binance.klines("BTCUSDT", "1h", "spot", start="2022-10-01")["close"]
pe = binance.klines("ETHUSDT", "1h", "spot", start="2022-10-01")["close"]
past = np.log(pb).diff().abs().resample("1D").sum().rolling(7).mean()
past.index = past.index + pd.Timedelta("1D")
common = dict(horizons=["1D", "3D", "7D"], primary="3D", expected_sign=1, max_age="2D", n_perm=2000, vol_window=168)
variants = [
    {"name": "c2h_eth_btc", "primary": True, "description": "ln(1+ETH cold->hot) z90 vs |ret| BTC fwd 3D, control vol pasada 7d",
     "result": battery.continuous(zs(eth_c2h), abs_proxy(pb), controls={"past_absret_7d": past.dropna()}, **common)},
    {"name": "internal_total", "description": "volumen interno total (cualquier dirección) vs |ret| BTC",
     "result": battery.continuous(zs(tot_int), abs_proxy(pb), controls={"past_absret_7d": past.dropna()}, **common)},
    {"name": "c2h_big_n", "description": "nº de transferencias cold->hot >=100 ETH vs |ret| BTC",
     "result": battery.continuous(zs(n_big), abs_proxy(pb), controls={"past_absret_7d": past.dropna()}, **common)},
    {"name": "c2h_eth_eth", "description": "mismo que primaria vs |ret| ETH",
     "result": battery.continuous(zs(eth_c2h), abs_proxy(pe), **common)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(
    ID, TITLE, variants=variants, tester="T2 (apoyo a T5)",
    override=verdict.REFUTED,
    override_reason=("El diseño fijado exigía que el IC sobreviva al control por vol realizada Y por movimiento absoluto pasado de 7d. "
                     "partial_all_controls: IC 0.031 (p=0.72) vs IC bruto 0.26: la señal es clustering de vol (actividad de exchanges ~ régimen de vol), no información adicional. "
                     "El auto-veredicto solo miró el control por rv (0.156, p=0.04). Redundante con la persistencia de la vol (parcial HAR 0,078, p=0,055; heterogéneo entre fases, fase 2 0,14), según review/K2-09_check.py (df26f9f) de R: control HAR (|r| pasado 1D/7D/30D) sobre el diario completo; fases 0.025/0.065/0.142; correlación de la señal con el |r| de 7d ≈ 0.4. Mismo criterio que K1-21 (❌ por parcial no significativo)."),
    data_sources=[
        {"name": "BigQuery crypto_ethereum.transactions (agregado por día/origen/destino)", "url": "https://console.cloud.google.com/bigquery?p=bigquery-public-data&d=crypto_ethereum",
         "range": f"{days[0]:%Y-%m-%d}..{days[-1]:%Y-%m-%d}, 237 GB, {len(df)} filas agregadas"},
        {"name": "dawsbot/eth-labels (exchanges)", "url": LABELS, "range": f"{len(e)} direcciones"},
        {"name": "Binance spot BTCUSDT/ETHUSDT 1h", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/", "range": "2022-10.."}],
    notes=(f"PROXY heurístico cold/hot (etiquetas dawsbot sin Binance; solo ETH nativo directo). Sesgo de universo: etiquetas actuales, no point-in-time. "
           f"Eventos cold->hot: {int((c2h['n']).sum())} tx en {int((eth_c2h>0).sum())} días de {len(days)}. Clasificación por actividad saliente a EXT (90 d previos), sin etiqueta oficial. "
           "Sin internal transfers ni tokens (stablecoins) que son gran parte de los movimientos reales de exchanges."))
print(doc["verdict"], doc["verdict_reasons"])
