# Pre-registro ronda 7M · prima de Coinbase en la apertura de EE. UU. (familia 16 de busqueda-continua) — @quant, 2026-11-30

Escrito antes de correr. Condición de la cola cumplida: en 7L, P1/P2 dieron bruto IS > 0 (+0,13 / +0,20 % por trade).
Reusa los datos de 7L (Coinbase <C>-USD, USDT-USD y Binance spot 1 h, ya en disco). Código `r7m_run.py` (copia de `r7l_run.py` con otra señal).
N acumulado 751 → **759** (2 hipótesis × 4 variantes = 8 reglas).

## Mecanismo
Los compradores en USD de EE. UU. (ETF, custodios, tesorerías) ejecutan durante la sesión de la bolsa, en general por TWAP.
La prima de Coinbase en la primera hora y media de la sesión revela el lado y el tamaño de ese flujo; si se ejecuta en partes,
el resto de la sesión debería empujar al perp de Binance en la misma dirección durante 4-8 h.

## No probado antes
H3 (ronda 4) fue momentum de sesión por precio; S4 (6D) flujo diario de ETF del día anterior; 7L P1/P2 usaron la prima a toda hora.
Ninguna ronda usó la prima de Coinbase condicionada a la apertura de la bolsa de EE. UU.

## Señal
P = log(CB / (USDTUSD × BN)) como en 7L. Pares con P ≥ 3 años en IS: BTC, ETH, SOL, DOGE (XRP y BNB quedan fuera, igual que en 7L).
Hora en America/New_York (con horario de verano). Solo lunes a viernes; feriados de EE. UU. no se excluyen.
Ventana de apertura = barras 1 h que empiezan 09:00 y 10:00 NY. Decisión al cierre de la barra de 10:00 NY (11:00 NY); ejecución al open siguiente.
- **M1 · cambio de prima en la apertura**: D = media(P en la ventana) − media(P en las 24 barras previas a 09:00 NY). z de D contra los 60 días hábiles anteriores incluido el actual.
- **M2 · nivel de prima en la apertura**: L = media(P en la ventana); z de L contra los 60 días hábiles.
z ≥ k → long; z ≤ −k → short; H barras. k ∈ {1,0; 1,5} × H ∈ {4, 8}. Una posición por par a la vez.

## Resto igual que 7L
0,14 % RT + funding, Sharpe diario MTM, 1/4 de la cartera por par (1/6 por par como en hf_lib, los pares ausentes quedan en caja).
IS 2021-06-01 → 2026-05-31; OOS desde 2026-06-01 sellado hasta `out/r7m_IS_frozen.json`. Elección por Sharpe IS. WF 730/182.
Controles (no suman a N): placebo de tiempo (circular 7-180 días, 50 réplicas, semilla 20261130), ±20 % de k y H, costos ×2, mitades, toro/oso, corr. con la 6.
Veredicto: edge = CRITERIO §5.1 completo con N 759 y placebo p < 0,05; débil = SR IS > 0, WF > 0, placebo p < 0,10; si no, refutada.
