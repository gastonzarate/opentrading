# Pre-registro ronda 7H · mapa estimado de liquidaciones (familia 10 de busqueda-continua) — @quant, 2026-11-30

Escrito antes de correr nada. Código: `r7h_run.py`. N acumulado 683 → **691** (8 reglas).

## Mecanismo
Cada aumento de open interest abre posiciones a un precio conocido (el close de la barra). Con apalancamiento λ,
los largos nuevos se liquidan en P·(1 − 1/λ) y los cortos en P·(1 + 1/λ). Donde se acumulan esos niveles hay flujo
forzado esperando: los traders grandes y los market makers empujan el precio hacia ahí porque la cascada les da
contraparte. El precio es atraído hacia el lado con más liquidaciones cercanas.

## No probado antes
M7 (5A) y H8 (ronda 4) reaccionan a la caída de OI **después** de la cascada. 8 (forceOrder) espera datos reales.
Ninguna ronda estimó los niveles de liquidación **antes** ni operó la atracción hacia ellos.

## Datos y simulación
- OI 5 m de data.binance.vision metrics (caché r5a; BTC/ETH/SOL/BNB/XRP desde 2021-01 o 2021-12, DOGE desde 2021-12), llevado a 1 h (último valor).
- Velas 1 h, 6 pares, IS desde la primera barra con OI hasta 2026-05-31; OOS desde 2026-06-01 sellado hasta `out/r7h_IS_frozen.json`.
- Entrada y salida al open siguiente (`hf_lib.trades_from_signals`), 0,14 % RT + funding, Sharpe diario MTM, 1/6 por par.

## Mapa
- Bins de log-precio de 0,25 %. En cada barra: ΔOI⁺ = max(OI_t − OI_{t−1}, 0) en contratos.
  Largos nuevos = f·ΔOI⁺ al nivel close·(1 − 1/λ); cortos nuevos = (1 − f)·ΔOI⁺ al nivel close·(1 + 1/λ).
- La masa decae con vida media de 7 días (posiciones que cierran) y se borra cuando el rango [low, high] de una barra la cruza (liquidada).
- Masa cercana: A = cortos a liquidar entre close y close·1,02; B = largos entre close·0,98 y close.
  Normalizada por el OI actual. Señal si (A + B)/OI ≥ su percentil 90 de las últimas 720 barras (causal) y |A − B|/(A + B) ≥ 0,5:
  long si A > B (imán arriba), short si B > A. Salida por tiempo H.

## Hipótesis y variantes
- **K1 · imán con reparto simétrico** (f = 0,5): λ ∈ {10, 25} × H ∈ {4, 12}.
- **K2 · imán con reparto por agresor** (f = taker_buy / volumen de la barra): λ ∈ {10, 25} × H ∈ {4, 12}.

Elección: mejor Sharpe diario IS de cada hipótesis. WF 730/182 desde 2023-01-01.

## Controles (no suman a N)
- Placebo de dirección: misma barra de señal, dirección al azar (50 réplicas, semilla 20261130): p = fracción ≥ real.
- ±20 % del umbral 0,5 de dominancia y de H.

## Veredicto
edge = CRITERIO §5.1 completo (≥ 100 trades, SR IS ≥ 1, WF ≥ 0,5, DSR ≥ 0,90 con N 691, costos ×2 > 0, ±20 % sin cambio de signo) y placebo p < 0,05.
débil = PnL IS > 0, WF > 0 y placebo p < 0,10 sin cumplir §5.1. refutada = el resto.
