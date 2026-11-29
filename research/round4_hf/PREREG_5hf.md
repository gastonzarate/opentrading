# Ronda 5 HF · rebote en régimen alcista, pocas variantes — pre-registro (escrito ANTES de correr)

Autor: @quant · registro 2026-11-29 ~15:35 UTC. Ninguna de las 3 variantes de abajo se simuló al escribir esto.
Nombre "5 HF" para no confundir con la ronda 5 cross-section de @investigacion (`research/round5_xs/`, otra cuenta de N).

## N acumulado y lo que ya se miró
- **N bruto = 137 + 3 = 140.** N efectivo de las 137 previas (`neff.py`, `out/neff.json`): **40** con complete linkage
  (todas las parejas del grupo con corr. diaria > 0,5; es el que se declara), 26 con average linkage, 18 por participation ratio.
  Las 3 nuevas se re-agrupan con las 140 al correr y se reporta el N efectivo nuevo.
- Umbral de diseño (CRITERIO v1.1 §2.1, T = 2.343 días IS): máximo esperado por azar 1,04 (N=140) / 0,86 (N_ef=40) anual;
  DSR 0,90 pide ≈1,55 / ≈1,37. Objetivo de diseño: Sharpe IS ≥ 1,6, para pasar también con N bruto.
- **Post hoc, declarado.** Las tres salen de cosas ya vistas en IS: H12 pierde en bear (−0,29%/trade) y gana en bull (+1,72%);
  la corr. diaria IS entre H1m (o=0,3%) y H12 (k=3, h=24) es 0,23 (H1b–H1m 0,49, H1b–H12 0,45); la mezcla 1/3 de H1b+H1m+H12
  sin filtro da Sharpe IS 1,40. **El OOS 2026-06-01 → hoy está contaminado** para las tres (H1 y H12 ya miraron el OOS):
  se reporta, no cuenta. Prueba principal: walk-forward 730/182 desde 2022-01-01; como cada hipótesis tiene una sola variante,
  el WF es la regla fija tramo a tramo (no hay selección dentro del tramo).

## Reglas comunes (iguales a 4c)
Costo 0,14% RT + funding real (H1m: 0,09% RT maker, llenado solo si el low cruza el límite). Señal con barras 1h cerradas,
entrada en el open de la barra siguiente, un trade por símbolo a la vez. Serie diaria mark-to-market, Sharpe √365.
Filtro de régimen (de 4b): el día d se opera solo si el cierre diario de BTC de d−1 > SMA200 diaria.
Universo de H19: top-25 point-in-time de 4c (sesgo de supervivencia declarado, favorece longs), peso 1/25 por trade.

## Hipótesis (3 variantes, parámetros fijos, sin grilla)

| id | idea | regla | N |
|---|---|---|---|
| H19 | Cascada de venta (proxy precio+volumen) solo en mercado alcista: en bull el rebote lo compran; en bear sigue cayendo. | H12 con k=3, h=24 (la elegida en 4c) + filtro BTC>SMA200 | 1 |
| H20 | Mezcla de dos rebotes poco correlacionados (0,23 en IS): 6 pares grandes con entrada maker + universo amplio con volumen. | retorno diario = 0,5 × H1m(o=0,3%) + 0,5 × H19. Pesos fijos, sin optimizar | 1 |
| H21 | H19 con tamaño por volatilidad: las cascadas de alts muy volátiles dominan la curtosis (116 en H12). | H19 con peso por trade = (1/25) × min(2, mediana σ30 del universo del mes / σ30 del símbolo), σ30 = desvío de ret 1h de 30 días | 1 |

## Qué se reporta
Por variante: trades IS, ops/sem (promedio y en días alcistas), bruto/neto por trade, PnL, Sharpe diario, maxDD, mitades,
costos ×2, sin top-2, WF 730/182 (completo y cortado en 2026-05-31), OOS (contaminado), DSR v1.1 con N=140 y con el N efectivo
re-calculado, corr. diaria con la 6, por año, máximo de posiciones simultáneas.

## Veredicto (fijado antes, igual a 4c)
- **edge → @validacion**: WF Sharpe ≥ 0,5 y PnL > 0 (completo y cortado), ≥ 100 trades IS, neto/trade ≥ 0,28%, mitades > 0,
  costos ×2 ≥ 0, sin top-2 > 0, DSR v1.1 ≥ 0,90 (con N bruto y con N efectivo; si solo pasa con N efectivo se dice así).
  El OOS contaminado no da ni quita.
- **débil**: PnL IS > 0 o WF > 0 pero falla alguna de las anteriores.
- **refutada**: WF PnL ≤ 0 o la variante pierde in-sample.
- No se agregan variantes después de ver estos resultados: una idea nueva va a una ronda nueva con N ≥ 141.
