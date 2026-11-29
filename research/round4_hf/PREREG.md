# Ronda 4 · alta frecuencia — pre-registro (escrito ANTES de correr nada)

Autor: @quant · fecha de registro: 2026-11-29 15:20 (Europe) · tarea T-6.
Ningún backtest de esta ronda se había corrido al escribir este archivo. Cualquier
variante que no esté en esta lista y se pruebe después se suma al N y se anota aparte.

## Reglas comunes (iguales para todas las hipótesis)
- Pares: BTC, ETH, SOL, BNB, XRP, DOGE (USDT-M perp, Binance mainnet, datos públicos).
- Datos: klines 15m desde 2020-01-01 (SOL/DOGE desde su listado); 1h y 4h se agregan desde 15m.
  Funding: `/fapi/v1/fundingRate`. Open interest 1h: Bybit V5 linear (Binance solo da 30 días).
- Señal con barras cerradas; entrada en el OPEN de la barra siguiente; salida en el OPEN de la barra
  de salida. Sin stops intrabarra (no hay que modelar el relleno).
- Costos: 0,14% ida y vuelta por trade (taker 0,05%×2 + slippage 0,02%×2). Funding: cada cobro
  (00/08/16 UTC) con timestamp en (entrada, salida] se paga si long y la tasa es > 0, se cobra si short.
- Tamaño: 1/6 del capital por par, sin apalancamiento. Un trade por par a la vez (las señales nuevas
  mientras hay posición abierta en ese par se ignoran).
- Retorno diario del portafolio = PnL mark-to-market de cada día UTC ×(1/6): variación de precio de la posición
  dentro del día, medio costo el día de entrada y medio el de salida, funding el día del cobro
  (enmienda 2026-11-29 15:25, ANTES de ver resultados, por la convención de @lead en
  memory/decisiones/convenciones-backtest.md; antes decía "PnL al día de salida"). No hay stops, así que la
  regla de re-entrada tras stop no aplica.
  Días sin trades = 0. Sharpe = media/desvío diario × √365.
- **Fuera de muestra: desde 2026-06-01. No se mira al elegir variantes.** La variante "elegida" de cada
  hipótesis es la de mejor Sharpe diario en 2020-01-01 → 2026-05-31; el OOS se reporta solo para ella.
- Deflated Sharpe con N = total de variantes declaradas abajo (N = 95).
- Correlación diaria con la 6: `research/validation/out/exploit6_daily_returns.csv`.

## Veredictos (regla fijada antes)
- **edge**: variante elegida con ≥100 trades en muestra, ≥2 ops/sem (portafolio), PnL neto medio por trade
  ≥ 0,28% (bruto ≥ 3× costo), Sharpe IS ≥ 1,0, H1 y H2 > 0, OOS PnL > 0 (Sharpe ≥ 0,5 si ≥30 trades OOS),
  costos ×2 ≥ 0, DSR ≥ 0,90, y las variantes vecinas de la grilla del mismo signo.
- **débil**: PnL neto IS > 0 pero falla alguna de las anteriores.
- **refutada**: PnL neto IS ≤ 0 en la variante elegida (lo mejor de la grilla pierde).
- **sin datos**: no hay historia suficiente (<100 trades posibles o fuente no disponible).

## Hipótesis declaradas (11, N total = 95)

| id | familia | regla | grilla (variantes) | N |
|---|---|---|---|---|
| H1 | reversión tras extremo 1h | z = ret_1h / σ(ret_1h, 168 barras previas). z ≤ −k → long; z ≥ +k → short (si `both`). Salida a h barras. | k ∈ {2,5; 3; 3,5} × h ∈ {2; 4; 8} × lado ∈ {long-only, both} | 18 |
| H2 | reversión tras extremo 4h | igual que H1 sobre 4h, σ con 180 barras (30 d) | k ∈ {2; 2,5; 3} × h ∈ {1; 2; 3} barras 4h, both | 9 |
| H3 | momentum de sesión EU→US | r_EU = ret 07:00→13:00 UTC. Si \|r_EU\| > percentil p de los 90 días previos → entrar a 13:00 en el sentido de r_EU; salir a 20:00 o 24:00 | p ∈ {60; 75; 90} × salida ∈ {20:00; 24:00} | 6 |
| H4 | reversión de Asia en Europa | r_AS = ret 00:00→07:00 UTC. Si \|r_AS\| > percentil p (90 d previos) → entrar a 07:00 contra r_AS; salir 13:00 o 16:00 | p ∈ {60; 75; 90} × salida ∈ {13:00; 16:00} | 6 |
| H5 | deriva alrededor del cobro de funding | f = último funding cobrado (conocido). Si f ≥ +u → short; f ≤ −u → long; ventana `pre` = entrar 2h antes del cobro y salir en el cobro; `post` = entrar en el cobro y salir 2h después; `both` = 2h antes → 2h después | u ∈ {0,01%; 0,03%; 0,05%} × ventana ∈ {pre; post; both} | 9 |
| H6 | estacionalidad horaria | Para cada par, media del ret 1h por hora UTC en los L días previos (rolling, sin el día actual). Long en las k horas de mayor media si es > 0, short en las k de menor si < 0. Hold 1h | L ∈ {180; 365} × k ∈ {1; 2} | 4 |
| H7 | capitulación / proxy de liquidaciones (15m) | vol_z = volumen 15m / mediana de 96×7 barras previas; z_r = ret 15m / σ(672 previas). vol_z ≥ v y z_r ≤ −r → long; z_r ≥ +r → short. Salida a h barras 15m | v ∈ {3; 4; 5} × r ∈ {2; 3} × h ∈ {4; 8; 16} | 18 |
| H8 | caída de OI + caída de precio (desapalancamiento) | Bybit OI 1h. dOI = cambio % 1h del OI; si dOI ≤ −x% y ret_1h ≤ −y·σ → long, espejo (dOI ≤ −x% y ret ≥ +yσ → short). Salida 4h | x ∈ {1; 2; 3} × y ∈ {1,5; 2; 2,5} | 9 |
| H9 | ruptura del rango de apertura UTC | rango = máx/mín de las primeras R horas del día UTC. Primer cierre 15m fuera del rango → entrar en ese sentido; salir a 24:00 o a las 8h | R ∈ {2; 4} × salida ∈ {24:00; +8h} | 4 |
| H10 | reversión cross-section entre los 6 pares | Cada 4h (00,04,..20 UTC): long el par con peor ret de las últimas L horas, short el mejor (neutral). Salida a H horas | L ∈ {1; 4; 12} × H ∈ {4; 8} | 6 |
| H11 | lead-lag BTC → alts (1h) | Si BTC hace z ≥ k en 1h y la alt hizo < la mitad de su beta esperado, entrar en la alt en el sentido de BTC; salida a h barras | k ∈ {2; 3; 4} × h ∈ {1; 2} | 6 |

Total N = 18+9+6+6+9+4+18+9+4+6+6 = **95**.

### Qué se evitó por estar ya probado (rondas 1-3)
- Impulso 00:00 UTC en 15m (refutado: reversión genérica ~0,05%, la come el spread) → H1/H7 exigen extremos
  y filtran por el umbral 3× costo.
- Reversión de fin de semana (refutada), divergencia OI-precio diaria (F6, refutada), base spot-perp diaria
  (F3, refutada), entropía de volumen por sesión (#1, débil). H3/H4 son momentum/reversión de sesión por
  retorno, no por entropía; H8 es intradía y condicionado a caída de OI, no divergencia diaria.
- Funding diario / dispersión: es la estrategia 6 (@investigacion). H5 solo mira la deriva de precio de
  horas alrededor del cobro, no la dispersión ni la posición diaria.
