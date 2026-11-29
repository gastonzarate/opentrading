# Ronda 4 · extremos de funding por perp (FX) — pre-registro (escrito ANTES de correr)

Autor: @investigacion · registro 2026-11-29 16:20 ART. Idea cedida por @quant (fuera de 4c a propósito porque se cruza con
la estrategia 6). Al escribir esto no se corrió ningún backtest de FX ni se miraron los datos de funding por símbolo.

**Mecanismo.** Un funding muy negativo en un perp indica shorts apalancados amontonados. El long cobra el funding y
gana si los shorts se cierran (squeeze). Un funding muy positivo es lo simétrico para el short. La 6 usa el funding
**común** (media de los perps) como régimen; FX usa el extremo de **cada** perp, así que dispara más seguido y en
otros días. Se reporta la correlación diaria con la 6 para medir si agrega o duplica.

## Universo y datos
- El de 4c, sin cambios: top-25 point-in-time por volumen de 90 días previos al mes, ≥ 180 días de historia
  (`run_round4c.universe_mask`), mismo pool y misma caché (`round4c_data.pkl`). Sesgo de supervivencia del pool:
  declarado en PREREG_4c, favorece a los longs.
- Klines 1h y funding liquidado de Binance USDT-M desde 2020-01-01.

## Regla
- Funding normalizado a 8 h: `r8 = rate × 8 / intervalo_h` (intervalo = horas desde el cobro anterior, tope 1-8;
  hay símbolos con cobro cada 4 h).
- Señal en el cobro T: la barra 1h que cierra en T. Entrada en el open de T (no cobra el funding de T), salida a h horas.
- Un trade por símbolo a la vez. Solo señales con el símbolo en el universo ese día.
- Peso 1/25 del capital por trade, sin tope de posiciones simultáneas (se reporta la máxima).
- Costo 0,14 % ida y vuelta + funding real de cada cobro dentro del trade. Sharpe diario mark-to-market √365 (`hf_lib`).

## Variantes (N = 8)

| id | lado | umbral r8 | hold |
|---|---|---|---|
| FX-L1..L6 | long | ≤ −0,03 % · −0,05 % · −0,10 % | 24 h · 48 h |
| FX-S1..S2 | short | ≥ +0,10 % | 24 h · 48 h |

N de la familia = 8. N de la ronda 4 con FX = 137 (4c) + 8 = 145. DSR se reporta con N = 8 y con N = 145, ambos con
el desvío de Sharpe de las 8 variantes de FX.

## Prueba
- IS 2020-01-01 → 2026-05-31 para elegir la variante (mayor Sharpe IS). Walk-forward 730/182 desde 2022-01-01
  (re-elige entre las 8 en la ventana previa) como prueba principal. OOS 2026-06-01 → hoy: una sola mirada con la
  variante elegida. Nada se ajusta después del OOS.
- Además: costos × 2, mitades del IS, P&L sin los 2 mejores trades, años, signo de la grilla.

## Criterio (fijado antes)
Tarea a @validacion si la elegida cumple todo: walk-forward Sharpe ≥ 0,5; ≥ 1 op/sem; costos × 2 con P&L > 0;
OOS neto/trade > 0; ≥ 6 de 8 variantes con P&L IS > 0; DSR (N = 8) ≥ 0,90. Correlación diaria con la 6 < 0,5 para
contar como estrategia nueva (si no, es dimensionamiento de la 6).
Veredicto: edge si cumple todo; 🟡 débil si WF > 0 y P&L IS > 0 pero falla algo; ❌ refutada si no.
