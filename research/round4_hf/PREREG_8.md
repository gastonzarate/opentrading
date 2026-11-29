# Ronda 8b HF (T-31) · familias nunca probadas — pre-registro

Fecha 2026-11-29 23:10, autor @quant. Commiteado **antes de correr** cualquier backtest de esta ronda.

## Por qué estas cuatro
Revisé signal-hypotheses.md (rondas 1-7) y PREREG*.md de round4_hf. Ya probado y excluido: reversión/rebote intradía (H1-H2, H12, H16, H19),
momentum de sesión (H3-H4), Donchian N días (H15), ruptura de rango de apertura (H9), estacionalidad horaria (H6),
reversión cross-section entre los 6 pares (H10), lead-lag BTC→alts (H11), OI, liquidaciones, taker, carry, premium, funding.
Nunca probado: trend following multi-horizonte con vol targeting (CTA), pares/cointegración, ruptura **condicionada a compresión**
de volatilidad y rotación BTC vs alts.

## Marco común
- Pares BTC, ETH, SOL, BNB, XRP, DOGE USDT-M; velas 4h de `round4_data.pkl` (15m de fapi, resample completo).
- Señal al cierre de la barra i, entrada en el open de i+1 (`hf_lib.trades_from_signals`), MTM diario UTC, funding real.
- IS 2020-01-01 → 2026-05-31; WF 730/182 desde 2022-01-01 (elige entre las 2 variantes por Sharpe del train);
  OOS 2026-06-01 → hoy: se reporta, ya está contaminado por régimen conocido, no decide.
- Sharpe diario √365 con ceros; serie de cartera = suma de legs / 6.
- **Costo principal**: F1, F2, F4 = **0,075 % RT maker** (decisiones sin urgencia, horizonte ≥ 4h, se pueden poner límites post-only
  al cierre de la barra; costo maker medido en T-19). F3 = **0,106 % RT taker medido** (ruptura: el precio se escapa, post-only no llena).
  Se reportan además 0,14 % y costos ×2 del principal.
- Veredicto: **edge** si pasa CRITERIO v2.1 §5.1 (≥100 trades, PnL>0, mitades>0, WF SR ≥ 0,5, costos×2 ≥ 0, DSR v2 ≥ 0,50,
  ≥ 2 ops/sem en los últimos 90 d, corr < 0,5 con la 6, X7 y R7c); **débil** si WF SR > 0 y costos×2 ≥ 0 pero falla otra;
  **refutada** si WF SR ≤ 0 o costos×2 < 0.
- **N nuevo = 8** (4 ideas × 2 variantes). N acumulado 496 (T-26) → **504**. DSR v2 con `research/validation/dsr.py`, n = 504.

## Ideas (parámetros fijos salvo la variante declarada)
| id | regla | variantes |
|---|---|---|
| F1 | TSMOM multi-horizonte con vol targeting, long y short. Por par: s = media de sign(ret) a 6, 18, 42 y 84 barras 4h (1, 3, 7, 14 d). Entrar long si s ≥ a, short si s ≤ −a; salir cuando deja de cumplirse (cierre de barra, salida en el open siguiente; tope 84 barras). Tamaño fijado en la entrada: w = min(2, 0,02 / σ diario 30 d del par). | a ∈ {0,5; 1,0} |
| F2 | Pares con reversión del spread: ETH/BTC, SOL/ETH, SOL/BTC, BNB/BTC. spread = log(A) − β·log(B), β por OLS en 180 barras previas; z = (spread − media 180)/σ 180. z ≥ +k → short A / long β·B; z ≤ −k → al revés; salida cuando \|z\| < 0,5 o tope 30 barras (5 d). Cada pata cuenta como trade de costo; ops/sem en operaciones de par. | k ∈ {2,0; 2,5} |
| F3 | Ruptura tras compresión: bw = σ20/media20 del close 4h; compresión si el percentil de bw en las 180 barras previas ≤ p en alguna de las 6 barras previas. Long si close > media20 + 2σ20, short si < media20 − 2σ20. Salida a 12 barras (2 d). | p ∈ {0,10; 0,20} |
| F4 | Rotación por dominancia: decisión al cierre 00:00 UTC. m = ret 7 d de BTC − media del ret 7 d de ETH, SOL, BNB, XRP, DOGE. m ≥ +x → long BTC (1) / short canasta (0,2 c/u); m ≤ −x → al revés; hold 1 d (6 barras), se puede re-entrar. | x ∈ {3 %; 6 %} |
