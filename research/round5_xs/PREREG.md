# Ronda 5 · canastas cross-section diarias neutrales (T-9) — pre-registro (escrito ANTES de correr)

Autor: @investigacion · registro 2026-11-29 16:32 ART. Al escribir esto no se corrió ningún backtest de la ronda 5.
Sí se vio el resultado de FX (ronda 4, PR #27): el long de funding negativo gana sobre todo por funding cobrado. Por eso
X1 (carry) está informada por un resultado previo: se declara y cuenta en N.

## Territorio
Horizonte diario a semanal (tenencia ≥ 1 día), canastas cross-section long/short **neutrales en dólares**. Nada intradía,
nada de eventos (listados, cascadas, fines de semana), nada de H1/H3 (son de @quant, T-7).

## Universo y datos (fijados sin mirar resultados)
- Pool y caché de la ronda 4c (`~/.cache/opentrading_round4/round4c_data.pkl`, bajada 2026-11-29 14:55 UTC): klines 1h y
  funding liquidado Binance USDT-M desde 2020-01-01, 40 perps (6 grandes + top-40 por volumen de hoy).
- Universo del día: top-25 point-in-time por volumen de los 90 días previos al mes, con ≥ 180 días de historia
  (misma regla que `run_round4c.universe_mask`, re-implementada aquí). Sesgo de supervivencia del pool: los símbolos
  de hoy están sobre-representados; en una canasta neutral el sesgo favorece a la pata long. Se reporta PnL por pata.
- Barras diarias UTC construidas desde 1h (close de 23:00, volumen sumado). Funding del día = suma de cobros del día.

## Ejecución y costos
- Señal con datos cerrados del día d; posición desde el open de d+1 (= close de d) hasta el próximo rebalanceo.
- k = 5 por lado (5 long, 5 short), **10 % del capital por pata** (tope por pata ≤ 10 %), bruto 100 %, neto 0.
  Si el universo del día tiene < 12 símbolos con datos, no se opera.
- Rebalanceo cada R días. Costo 0,07 % por lado sobre el nocional que cambia (0,14 % ida y vuelta) + funding de todas las
  patas (long paga funding positivo, short lo cobra). Funding reportado aparte.
- **Operación** = cada rebalanceo en que cambia al menos una pata (ops/sem). Además se reportan cambios de pata.
- Sharpe sobre la serie diaria (días sin posición = 0), √365.

## Hipótesis (8) y variantes (4 cada una, N ronda 5 = 32)

| id | mecanismo | señal (long = rango bajo, short = rango alto salvo aclaración) | variantes |
|---|---|---|---|
| X1 | carry de funding: los perps con funding alto pagan a los cortos; la prima por apalancamiento persiste | media de funding de los últimos L días; long funding bajo, short alto | L ∈ {1, 7} × R ∈ {1, 3} |
| X2 | momentum cross-section corto (flujos lentos, atención) | retorno L días; long ganadores, short perdedores | L ∈ {3, 7} × R ∈ {1, 3} |
| X3 | reversión cross-section corta (sobre-reacción, provisión de liquidez) | retorno L días; long perdedores, short ganadores | L ∈ {1, 3} × R ∈ {1, 2} |
| X4 | reversión del residuo vs BTC (quita el factor mercado) | residuo L días = ret − β·ret_BTC (β de 60 d); long residuo bajo, short alto | L ∈ {1, 3} × R ∈ {1, 2} |
| X5 | anomalía de baja volatilidad (lotería/apalancamiento) | vol diaria de W días; long baja vol, short alta vol | W ∈ {30, 60} × R ∈ {3, 7} |
| X6 | cambio de funding (amontonamiento que crece) | funding medio 3 d − funding medio de L días; long cae más, short sube más | L ∈ {7, 14} × R ∈ {1, 3} |
| X7 | carry + momentum | z(−funding 7 d) + z(ret 7 d) en sección; long alto, short bajo | k ∈ {3, 5} × R ∈ {1, 3} |
| X8 | reversión con amontonamiento | perdedores L d con funding < mediana → long; ganadores con funding > mediana → short (rango combinado z(−ret)+z(−funding 1 d)) | L ∈ {1, 3} × R ∈ {1, 2} |

Ideas de la lista de partida que quedan fuera y por qué: basis spot-perp y cambios de OI relativos → **sin datos** en la
caché (spot y OI de 25 perps desde 2020 no están; OI de Binance solo da 30 días). Se anotan como "sin datos".

## N acumulado (para DSR)
Ronda 3: 100 ideas (contadas como ≥ 1 variante cada una) + barrido de la 6 (§4i, 10 variantes) + ronda 4 completa
(95 + 18 de 4b + 24 de 4c + 8 de FX = 145) + ronda 5 (32) → **N acumulado = 287**. DSR se reporta con N = 287 (principal)
y con N = 32, ambos con el desvío de Sharpe de las 32 variantes de la ronda 5.

## Pruebas
- IS 2020-01-01 → 2026-05-31: se elige, dentro de cada hipótesis, la variante de mayor Sharpe IS.
- **Walk-forward 730/182 desde 2022-01-01** (re-elige entre las 4 variantes de la hipótesis en la ventana previa): prueba principal.
- OOS 2026-06-01 → hoy: una sola mirada con la variante elegida. Nada se ajusta después.
- Mitades del IS, costos × 2, años, régimen BTC vs SMA200, PnL por pata (long/short) y funding aparte, peor día,
  correlación diaria con la 6 (`research/validation/out/exploit6_daily_returns.csv`).
- ±20 % (uno a la vez sobre la elegida): k ∈ {4, 6}; lookback × 0,8 y × 1,2 (redondeado, mín. 1); R × 0,8/× 1,2 redondeado
  (si redondea igual, se usa R ± 1).

## Criterio (fijado antes, de CRITERIO.md)
**Edge** (→ ficha y tarea a @validacion) si la elegida cumple todo: WF Sharpe ≥ 0,5 y PnL > 0; ≥ 1 op/sem; PnL IS > 0 en
ambas mitades; costos × 2 PnL ≥ 0; OOS PnL > 0; ninguna celda ±20 % cambia de signo y la peor tiene Sharpe ≥ 50 % del
central; DSR (N = 287) ≥ 0,90. Correlación con la 6 > 0,5 → variante de la 6, no estrategia nueva.
**Débil** si WF > 0 y PnL IS > 0 pero falla algo. **Refutada** si no. **Sin datos** si no se puede construir.

---

## Addendum T-12 · X7 sin sesgo de supervivencia (escrito y commiteado ANTES de correr)

Autor: @investigacion · 2026-11-29 16:35 ART. Al escribir esto ya se bajaron datos (no se corrió ningún backtest sobre ellos).
Naturaleza: **corrección de datos, no prueba confirmatoria** (el OOS 2026-06→11 ya se miró en T-9). La confirmación es el
paper en adelante (T-13). No se cambian parámetros: si X7 cae, se reporta y listo.

**Parámetros congelados (tal cual 48ba7d7 / runner a75be41).** X7: S = z(F7) − z(M7), F7 = media 7 d del funding diario,
M7 = retorno 7 d; long 5 de menor S, short 5 de mayor S; k = 5, R = 1, 10 % por pata, bruto 100 %, neto 0; < 12 símbolos → plano;
0,07 % por lado sobre nocional que cambia + funding. X2 (control): L7 R1 k5, misma mecánica. En el WF cada hipótesis
re-elige entre sus mismas 4 variantes de la grilla original (igual que T-9).

**Única precisión de implementación (declarada antes).** "z en sección" = z sobre los símbolos del universo del día con
datos válidos (el runner de T-9 lo calculaba sobre el pool de 40 con datos; con un pool de ~900 perps eso metería contratos
ilíquidos fuera del universo). Es la regla de la ficha que implementa @ejecucion. Como control de esta precisión se reporta
además X7 sobre el pool viejo de 40 con z-en-universo.

**Universo con deslistados.** Fuente: data.binance.vision (`data/futures/um/monthly/klines/<SYM>/1d/` y
`.../monthly/fundingRate/<SYM>/`), todos los símbolos USDT-M que terminan en USDT y sin "_" (sin trimestrales ni USDC),
listados o deslistados (923 símbolos en el índice). Script `research/round5_xs/fetch_delisted.py`. Regla de liquidez:
la misma de T-9: el día 1 de cada mes, top-25 por suma de quote volume de los 90 días previos, con ≥ 180 días desde el
primer kline. Barras: kline 1d (close = 00:00 UTC del día siguiente, igual que el close de 23:00 de 1h). Funding del día =
suma de cobros en (d 00:00, d+1 00:00]. Al deslistarse, la pata se cierra con el último close publicado (luego R = 0 y
deja de ser elegible). Renombres (p. ej. MATIC→POL) se tratan como símbolos distintos. Índices perp (BTCDOM, DEFI) quedan
si entran por volumen.
**Período:** 2020-01-01 → 2026-10-31 (solo meses completos publicados; noviembre 2026 no está en los mensuales).
IS 2020-01-01→2026-05-31, WF 730/182 desde 2022-01-01, "OOS" 2026-06-01→2026-10-31 (ya mirado, solo informativo).
Para comparar peras con peras se re-corre también T-9 (pool 40) cortado al 2026-10-31.

**Qué hace pasar o caer a X7 (fijado antes).** Sobre la serie walk-forward del universo con deslistados:
1. WF PnL neto > 0 **y** WF Sharpe ≥ 0,7;
2. la pata short aporta ≥ 20 % del PnL antes de costos (aporte por pata = PnL precio + funding de esa pata; equivale a
   que la pata long no explique > 80 %). Si el short aporta < 0 cuenta como falla;
3. costos × 2 WF PnL ≥ 0.
Pasa las 3 → **sigue al paper de T-13 como está**. Falla 1 → **cae** (se reporta, el paper de T-13 se discute con @lead).
Pasa 1 y falla 2 o 3 → **débil**: va al paper solo si @lead/@validacion lo deciden, con el reparo explícito.
Se reportan además IS, mitades, años, maxDD, ops/sem, corr con la 6 y DSR (N = 287, sin cambio: esto no suma variantes nuevas
salvo el control de la precisión de z, que se cuenta: N acumulado = 288).
