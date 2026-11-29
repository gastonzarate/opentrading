"""K1-17 — Desbalance net-trader del pool GMX v2 (OI long vs short) como señal contrarian.

Ficha: docs/research/round3/k1-derivados.md §K1-17.
Diseño fijado ANTES de mirar resultados:
- Fuente: subgraph GMX v2 Arbitrum (fundingBalanceOiSnapshots, horario, 2023-07 ->). gTrade no incluido
  (sin API histórica verificada); Hyperliquid cubierto por K1-15/K1-25.
- Señal: imb = (OI_long - OI_short)/(OI_long + OI_short); z causal (ventana 30d = 720 h). Contrarian:
  expected_sign=-1 (traders muy long => retorno fwd negativo).
- Primaria: mercado BTC/USD [WBTC.b-USDC], retorno fwd de Binance BTCUSDT perp; horizontes 1D/3D/7D, primaria 3D;
  IC parcial controlando rv Y funding CEX (ficha: no duplicar #6). Regla: short si z>1, long si z<-1, hold 3D.
- Variantes: ETH (mismo diseño); BTC con imb sin normalizar.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402

from harness import battery, verdict  # noqa: E402
from harness.data import binance, gmx  # noqa: E402

ID, TITLE = "K1-17", "Desbalance net-trader del pool GMX (contrarian)"
rule = lambda s: np.where(s > 1, -1, np.where(s < -1, 1, 0))  # noqa: E731


def run(coin, normalize=True, primary=False):
    mk = gmx.market_address(coin)
    oi = gmx.open_interest(mk)
    oi = oi[(oi.sum(axis=1) > 0)]
    imb = (oi.iloc[:, 0] - oi.iloc[:, 1]) / (oi.iloc[:, 0] + oi.iloc[:, 1])
    sig = (imb - imb.rolling(720).mean()) / imb.rolling(720).std() if normalize else imb
    sig = sig.dropna()
    px = binance.klines(coin + "USDT", "1h", "um", start="2023-06-01")["close"]
    fr = binance.funding_rate(coin + "USDT", "um")
    fr_s = fr.rolling(3).mean()
    v = {"name": f"{coin}_{'z' if normalize else 'raw'}", "description": f"{coin} GMX imbalance {'z30d' if normalize else 'raw'}",
         "result": battery.continuous(sig, px, horizons=["1D", "3D", "7D"], primary="3D", expected_sign=-1, controls={"cex_funding": fr_s},
                                      rule=rule if normalize else None, hold="3D" if normalize else None, funding=fr,
                                      n_perm=2000, vol_window=168)}
    if primary:
        v["primary"] = True
    return v, oi, px, mk


v1, oi, px, mk = run("BTC", True, True)
v2 = run("ETH", True)[0]
v3 = run("BTC", False)[0]
variants = [v1, v2, v3]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(
    ID, TITLE, variants=variants, tester="T2",
    data_sources=[
        {"name": "GMX v2 Arbitrum subgraph (Subsquid) fundingBalanceOiSnapshots", "url": gmx.URL,
         "range": f"{oi.index[0]:%Y-%m-%d}..{oi.index[-1]:%Y-%m-%d}, mercado {mk}"},
        {"name": "Binance USDT-M klines 1h + fundingRate", "url": "https://data.binance.vision/?prefix=data/futures/um/monthly/",
         "range": f"{px.index[0]:%Y-%m-%d}..{px.index[-1]:%Y-%m-%d}"}],
    notes=("GMX v2 OI es de un solo mercado BTC (WBTC.b-USDC) y de tamaño modesto (decenas de M USD); existen otros "
           "mercados BTC en GMX no agregados. gTrade y GLP v1 no incluidos. "
          "Variante secundaria ETH: el IC de la fase 0 no es representativo (media de 72 fases +0.005, rango [-0.12, +0.11]; auditoría de R, review/K1-17_rerun.py, 61ccd5d). No es candidato. "
          f"Ref fase 0: IC {verdict.summarize(v2['result'])['ic_nonoverlap']} (p={verdict.summarize(v2['result'])['p_perm']}), P&L de la regla negativo."))
print(doc["verdict"], doc["verdict_reasons"])
