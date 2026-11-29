import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
from harness import battery, verdict
from harness.data import binance

ID, TITLE = "K1-18", "Reversión del snap pre-settlement de funding (00/08/16 UTC)"
variants, srcs = [], []
for sym, prim in [("BTCUSDT", True), ("ETHUSDT", False)]:
    px = binance.klines(sym, "1h", "um")["close"]
    fr = binance.funding_rate(sym)
    lp = np.log(px)

    def build(hours, fund_hours=(0, 8, 16)):
        """Señal en cada hora de `hours` (UTC): -ret[-1h,0] solo si el retorno previo va en la dirección de la presión
        de pagadores (f>0 -> venta, f<0 -> compra). Funding usado = ultimo liquidado <= t (causal)."""
        idx = px.index[px.index.hour.isin(hours) & (px.index.minute == 0)]
        pre = (lp - lp.shift(1)).reindex(idx)
        f = fr.reindex(idx.union(fr.index)).ffill().reindex(idx)
        press = -np.sign(f)
        aligned = (np.sign(pre) == press)
        return (-pre * aligned.astype(float)).where(f.notna())

    settle, placebo = build([0, 8, 16]), build([4, 12, 20])
    common = dict(close=px, horizons=["1h", "2h", "4h"], expected_sign=1, funding=fr, n_perm=2000, vol_window=24 * 30, max_age="30min")
    rule = lambda s: np.where(s > 0, 1, 0)
    variants.append({"name": f"{sym}-settlement-reversal", "description": f"{sym}: -ret[-1h,0] cuando va a favor de la presion de pagadores; 00/08/16 UTC",
                     "primary": prim, "result": battery.continuous(settle, primary="4h", rule=rule, hold="4h", **common)})
    variants.append({"name": f"{sym}-placebo-04-12-20", "description": f"{sym}: misma logica en 04/12/20 UTC (sin marca de funding): placebo",
                     "result": battery.continuous(placebo, primary="4h", rule=rule, hold="4h", **common)})
    srcs.append({"name": f"Binance {sym} klines 1h + fundingRate", "url": "https://data.binance.vision/?prefix=data/futures/um/monthly/klines/BTCUSDT/1h/",
                 "range": f"{px.index[0]:%Y-%m-%d}..{px.index[-1]:%Y-%m-%d}"})
OV = {"override": verdict.REFUTED, "override_reason": "Placebo en 04/12/20 UTC (sin marca de funding) igual o mas fuerte (BTC IC 0.038 vs 0.035; ETH 0.043 vs 0.025): el efecto es reversion horaria generica, no mecanismo de settlement; P&L neto negativo; OOS se debilita."}
doc = verdict.write_result(ID, TITLE, variants=variants, **OV, tester="T1", data_sources=srcs[:1],
    notes="Primaria declarada: BTCUSDT, señal -ret[-1h,0] alineada con presion de pagadores del ultimo funding liquidado, horizonte 4h, 00/08/16 UTC. Placebo 04/12/20 UTC y ETH como variantes (4 en total; el placebo no es candidato a primaria). Funding usado = ultimo liquidado antes de t (causal).")

print(doc["verdict"], doc["verdict_reasons"])
