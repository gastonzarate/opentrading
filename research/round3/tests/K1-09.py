"""K1-09 — Max-pain drift hacia el vencimiento (mensuales/trimestrales de Deribit), con OI ESTIMADO.

Ficha: docs/research/round3/k1-derivados.md §K1-09.
El OI histórico por strike NO es público (solo snapshots mensuales de Tardis, ver K3-01). Proxy de OI por instrumento en t =
volumen acumulado negociado en ese instrumento hasta t (desde su listado), usando solo trades anteriores a t. Sobrestima el
OI (no descuenta cierres) pero conserva el perfil por strike. VALIDACIÓN: en cada snapshot real de Tardis se compara el max-pain
del proxy con el real (resultado en las notas).
Diseño fijado ANTES de mirar resultados:
- Eventos: expiries mensuales de Deribit (último viernes 08:00 UTC), BTC, 2019-2026 (~90).
- Señal en t = expiry - 48 h: (maxpain_proxy - spot)/spot, spot = index_price del último trade (causal).
- Primaria: IC (Spearman) señal vs retorno fwd 2D del spot (desde la primera barra 1h posterior a t, ~hasta el expiry), expected_sign=+1.
  Regla: sign(señal) si |señal|>1 %, hold 2D. Placebo/permutación del harness (>=2000 réplicas).
- Variantes: t = expiry-24 h (horizonte 1D); solo trimestrales; ETH.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from _t2opt import load_trades, max_pain  # noqa: E402
from _t2util import deribit_expiries  # noqa: E402

from harness import battery, verdict  # noqa: E402
from harness.data import binance, tardis_deribit as td  # noqa: E402

ID, TITLE = "K1-09", "Max-pain drift hacia el vencimiento (OI estimado por volumen)"
END = (pd.Timestamp.now(tz="UTC").normalize() - pd.Timedelta(days=1)).strftime("%Y-%m-%d")


def proxy_maxpain(tr, expiry, t):
    sub = tr[(tr["expiry"] == expiry) & (tr.index < t)]
    if len(sub) < 50:
        return None, None
    v = sub.groupby(["strike", "cp"])["amount"].sum().reset_index().rename(columns={"amount": "oi"})
    spot = float(sub["index_price"].iloc[-1])
    return max_pain(v), spot


def signals(cur, start, lead_h, quarterly=False):
    tr = load_trades(cur, start, END)
    ev = deribit_expiries(2019, 2026, quarterly_only=quarterly)
    ev = ev[(ev >= pd.Timestamp(start, tz="UTC") + pd.Timedelta(days=30)) & (ev <= pd.Timestamp(END, tz="UTC"))]
    out = {}
    for e in ev:
        t = e - pd.Timedelta(hours=lead_h)
        mp, spot = proxy_maxpain(tr, e, t)
        if mp:
            out[t] = (mp - spot) / spot
    return pd.Series(out).sort_index(), tr


def validate():
    """Proxy vs OI real en los snapshots Tardis (expiry mayor en 1-45 d): correlación de (maxpain-spot)/spot."""
    tr = load_trades("BTC", "2019-03-30", END)
    rows = []
    for d, s in td.all_snapshots("2019-04-01").items():
        b = s[s.symbol.str.startswith("BTC-")]
        if b.empty:
            continue
        at = b["snapshot_at"].iloc[0]
        dte = (b["expiration"] - at).dt.total_seconds() / 86400
        w = b[(dte >= 7) & (dte <= 45)]
        if w.empty:
            continue
        e = w.groupby("expiration")["open_interest"].sum().idxmax()
        x = w[w.expiration == e]
        real = max_pain(pd.DataFrame({"strike": x["strike_price"], "cp": np.where(x["type"] == "call", "C", "P"), "oi": x["open_interest"].fillna(0)}))
        mp, spot = proxy_maxpain(tr, e, at)
        if mp:
            rows.append((real / spot - 1, mp / spot - 1))
    a = np.array(rows)
    return (float(np.corrcoef(a[:, 0], a[:, 1])[0, 1]), len(a)) if len(a) > 5 else (None, len(a))


px = binance.klines("BTCUSDT", "1h", "spot", start="2019-03-01")["close"]
s48, tr = signals("BTC", "2019-03-30", 48)
s24, _ = signals("BTC", "2019-03-30", 24)
sq, _ = signals("BTC", "2019-03-30", 48, quarterly=True)
se, _ = signals("ETH", "2020-03-20", 48)
pe = binance.klines("ETHUSDT", "1h", "spot", start="2020-03-01")["close"]
rule = lambda s: np.where(s.abs() > 0.01, np.sign(s), 0)  # noqa: E731
mk = lambda sig, p, h: battery.continuous(sig, p, horizons=["1D", "2D", "3D"], primary=h, expected_sign=1, decision="on_update",  # noqa: E731
                                          rule=rule, hold=h, n_perm=2000, vol_window=168)
variants = [
    {"name": "mens_48h", "primary": True, "description": "mensuales, señal a expiry-48h, ret fwd 2D", "result": mk(s48, px, "2D")},
    {"name": "mens_24h", "description": "mensuales, señal a expiry-24h, ret fwd 1D", "result": mk(s24, px, "1D")},
    {"name": "trim_48h", "description": "solo trimestrales, expiry-48h", "result": mk(sq, px, "2D")},
    {"name": "ETH_48h", "description": "ETH mensuales, expiry-48h", "result": mk(se, pe, "2D")},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
corr, nval = validate()
doc = verdict.write_result(
    ID, TITLE, variants=variants, tester="T2",
    data_sources=[
        {"name": "Deribit history API trades de opciones", "url": "https://history.deribit.com/api/v2/public/get_last_trades_by_currency_and_time",
         "range": f"{s48.index[0]:%Y-%m-%d}..{s48.index[-1]:%Y-%m-%d}, {len(s48)} expiries BTC"},
        {"name": "Tardis free dumps (validación del proxy)", "url": "https://datasets.tardis.dev/v1/deribit/options_chain/2024/03/01/OPTIONS.csv.gz",
         "range": f"{nval} snapshots comparados"},
        {"name": "Binance spot klines 1h", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/", "range": "2019-03.."}],
    notes=(f"OI = volumen acumulado (proxy). Validación del proxy vs OI real en {nval} snapshots Tardis: corr de la distancia al max-pain = {corr}. "
           "n~85 eventos => poco poder. Con un proxy ruidoso, un null NO es prueba fuerte contra el mecanismo."))
print(doc["verdict"], doc["verdict_reasons"])
