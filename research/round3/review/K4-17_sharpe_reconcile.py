"""Conciliación del Sharpe neto de K4-17 (T4 0.45 vs R 0.8, ambos con 0.16 % RT).
R (T4_rerun.py) calculó un Sharpe POR TRADE: trades de 2 días en la fase 0 del no solapado, anualizado por
sqrt(trades/año). El harness calcula un Sharpe POR TIEMPO: posición diaria = regla(z_t) (re-decidida cada día,
hold 2D), P&L diario con costo por cambio de posición, anualizado por sqrt(365), incluidos los días sin posición.
Acá se reproduce el de tiempo con código propio.
"""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from harness.data import binance, chain  # noqa: E402  (datos)
fee = chain.daily_basefee(); lm = np.log(fee["mean"]); z = ((lm - lm.rolling(30).mean()) / lm.rolling(30).std()).dropna()
btc = binance.klines("BTCUSDT", "1d", "spot")["close"]
lr = pd.DataFrame({s: np.log(binance.klines(s, "1d", "spot")["close"]).diff() for s in chain.ALTS}).reindex(btc.index)
rel = (lr.mean(axis=1) - np.log(btc).diff()).fillna(0.0)          # log-retorno diario canasta − BTC, índice = fin de vela
pos = pd.Series(np.where(z > 1, 1.0, np.where(z < -1, -1.0, 0.0)), index=z.index).reindex(btc.index).fillna(0.0)
# la posición decidida en t (cierre) cobra el retorno de t a t+1
r_next = np.exp(rel.shift(-1)) - 1
cost = pos.diff().abs().fillna(pos.abs()) * 0.0016 / 2
net = (pos * r_next - cost).loc[z.index[0]:].dropna()
print({"frac_|z|>1": round(float((z.abs() > 1).mean()), 3), "dias": len(net), "exposicion": round(float((pos.loc[net.index] != 0).mean()), 3),
       "sharpe_tiempo": round(float(net.mean() / net.std(ddof=1) * np.sqrt(365.25)), 3),
       "ret_anual_%": round(float(net.mean() * 365.25 * 100), 2)})
# Dilución del harness: el P&L se calcula sobre TODA la serie de precios (BTC desde 2017) y la señal arranca en 2021.
full = (pos * r_next - cost).loc[btc.index[0]:].dropna()
print({"sharpe_serie_completa": round(float(full.mean() / full.std(ddof=1) * np.sqrt(365.25)), 3),
       "fraccion_con_senal": round(len(net) / len(full), 3),
       "sharpe_tiempo_x_sqrt(fraccion)": round(float(net.mean() / net.std(ddof=1) * np.sqrt(365.25) * np.sqrt(len(net) / len(full))), 3)})
