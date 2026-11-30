# Ronda 7E · cartera de las débiles vivas (@quant, familia 6) — registro previo

Escrito el 2026-11-30 03:30 (Europe/Madrid), **antes de combinar ninguna serie**. N global 653 → **655** (2 variantes).

## Por qué
Con N = 653 el DSR pide SR diario anual ≈ 1,9-2,2 a una señal suelta; ninguna HF pasa de 0,93. Las débiles vivas tienen mecanismos distintos
(tendencia, evento macro, shock de volatilidad implícita, cascada de OI) y correlación diaria baja entre sí y con la 6. Si los retornos son casi
independientes, el SR de la cartera crece ≈ con √(n efectivo). Es una hipótesis nueva: suma a N.

## Sesgo declarado
Los 5 miembros se eligieron **después** de ver su IS y su OOS 2026-06 → 2026-11. Por eso el IS combinado y el OOS ya visto **no deciden nada**:
este registro solo puede dar «débil» o «refutada». La única evidencia que puede subirla a candidata es **forward desde 2026-12-01**
con las reglas congeladas de cada miembro, sin tocar nada.

## Miembros (series diarias ya congeladas, sin re-optimizar)
| id | señal | serie | costo |
|---|---|---|---|
| F1 | TSMOM 1/3/7/14 d + vol target, 4 h (ronda 8) | out/daily_8_F1.csv | maker 0,075 % RT (como en ronda 8) |
| E2 | seguir FOMC 30 min → 24 h (6C) | out/daily_6C_E2_IS.csv | 0,14 % RT + funding |
| E3 | long CPI T−8 h → T+2 h (6C) | out/daily_6C_E3_IS.csv | 0,14 % RT + funding |
| D2 | shock DVOL 24 h z ≥ 2,5 → long 72 h (5C) | out/daily_5C_D2_IS.csv | 0,14 % RT + funding |
| M7 | cascada OI 15 m y rebote (5A) | out/daily_5A_M7_IS.csv | 0,14 % RT + funding |

## Variantes (2)
- V1 pesos iguales 1/5 del capital por miembro.
- V2 paridad de riesgo: peso ∝ 1/σ causal de 180 días del PnL diario de cada miembro (días con exposición), normalizado a suma 1, rebalanceo mensual; cartera reescalada a la volatilidad de V1.

## Medidas
IS común 2021-04-01 → 2026-05-31. SR diario √365, maxDD, PnL por año, bull/bear (BTC vs SMA200), correlación entre miembros y con la 6
(`research/validation/out/exploit6_daily_returns.csv`), top-5 días, DSR con N = 655 y con N = 2, ops/sem sumadas.
Veredicto: «débil» si SR IS ≥ 1,2, ningún año < −10 % y top-5 ≤ 30 %; si no, «refutada». Con «débil» se propone paper/forward a @lead.
