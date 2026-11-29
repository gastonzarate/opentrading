# Log de experimentos — OpenTrading

Una entrada por experimento: fecha, id, hipótesis, script y commit, parámetros, variantes
probadas (para corregir por búsqueda múltiple), resultado con costos y veredicto.
Las variantes se declaran en la entrada **antes** de correr; el resultado se agrega después.

Costos por defecto desde 2026-11-29 (criterio de @validacion): 0,14 % ida y vuelta
(taker 0,05 % × 2 + slippage 0,02 % × 2) + funding real. Fuera de muestra verdadero de la
estrategia 6: desde 2026-08-11.

---

## 2026-11-29 · T-2 · Estrategia 6: frecuencia y ampliación

- Script: `research/exploit6/e6_frequency.py` → `research/exploit6/results/e6_frequency.json`.
- Base: reimplementación del código de producción (`signal.py`, `config.py`), porque los
  scripts bt6v1..v10 del barrido de 2026-08-11 se perdieron.
- Hallazgo al leer el código: la señal en producción es
  `common_z > 0.5 y (disp_z < -0.25 O diff(disp) < 0)`; el libro de hipótesis la describe
  con AND. Se mide cuál de las dos reproduce lo documentado.
- Embudo: % de días con cada condición (common_z, dispersión OR/AND, BTC < SMA100) y su cruce.
- Variantes declaradas (8): V0 código v6.2 · V0and (regla del doc) · V1 sin gate ·
  V2 common_z > 0,25 · V3 hold 5 d · V4 sin condición de dispersión · V5 gate SMA50 ·
  V6 canasta BTC+ETH+SOL+BNB+XRP (mismo trigger, 1/5 cada uno). N acumulado de la 6 con el
  barrido de agosto: 10 + 8 = 18.
- Resultado (2020-02-13 → 2026-11-28, 2.481 días, netos de 0,14 % + funding, 1x):
  - Embudo: common_z > 0,5 se cumple el 33 % de los días; dispersión (OR) 69 %; BTC < SMA100 43 %.
    Señal sola 26 % de los días; con gate 10,4 %. **Frenan common_z y el gate**; la condición de
    dispersión casi no filtra (common_z + gate sin dispersión = 11,6 %). Además una posición por vez
    y hasta 3 días: los días ON seguidos se vuelven un solo trade.
  - V0 por año (trades, ops/sem, P&L): 2020 3/0,06/−0,3 % · 2021 10/0,19/+6,7 % · 2022 48/0,92/+32,9 % ·
    2023 17/0,33/−12,0 % · 2024 9/0,17/−2,3 % · 2025 23/0,44/+22,7 % · 2026 29/0,56/+21,6 %.
  - Régimen (V1 sin gate): bajista 135 trades +78 % Sharpe 1,02; alcista 204 trades −30 % Sharpe −0,31.

  | variante | trades | ops/sem | P&L neto | Sharpe | maxDD | sin top-2 | costos ×2 | OOS (n, P&L) |
  |---|---|---|---|---|---|---|---|---|
  | V0 código v6.2 | 139 | 0,39 | +69,4 % | 0,90 | −26,8 % | +52,2 % | +50,0 % | 1, −0,2 % |
  | V0and (doc) | 129 | 0,36 | +55,9 % | 0,75 | −25,9 % | +38,7 % | +37,8 % | 1, −0,2 % |
  | V1 sin gate | 339 | 0,96 | +48,3 % | 0,39 | −55,1 % | +26,8 % | +0,9 % | 12, −6,9 % |
  | V2 cz > 0,25 | 177 | 0,50 | +59,6 % | 0,62 | −31,1 % | +39,3 % | +34,9 % | 3, +4,2 % |
  | V3 hold 5 d | 135 | 0,38 | +70,4 % | 0,93 | −26,8 % | +52,3 % | +51,5 % | 1, −0,2 % |
  | V4 sin dispersión | 146 | 0,41 | +57,8 % | 0,70 | −33,7 % | +39,2 % | +37,4 % | 1, +1,5 % |
  | V5 gate SMA50 | 114 | 0,32 | +58,7 % | 0,91 | −16,4 % | +42,7 % | +42,7 % | 4, +0,8 % |
  | V6 canasta 5 pares (1/5) | 710 | 2,00 | +96,3 % | 1,13 | −20,2 % | +89,2 % | +76,4 % | 5, +0,1 % |

  V6 por par (Sharpe): BTC 0,90 · ETH 1,17 · SOL 0,95 · BNB 0,46 · XRP 1,24.
- Veredicto: **débil** para todas como estrategia nueva. Todo es dentro de muestra (parámetros
  fijados el 2026-08-11 sobre esta historia) y el OOS verdadero tiene 1–12 trades. Ninguna variante
  de un solo par pasa de 0,96 ops/sem, y la única que lo hace (V1) pierde fuera de muestra.
  V6 llega a 2 ops/sem pero son 5 patas del mismo trigger (correlación alta con la 6): es una
  forma de dimensionar la 6, no una estrategia independiente. V4 es la versión más simple
  (un umbral menos) y pierde Sharpe (0,90 → 0,70).
- Diferencia con @validacion (Sharpe 0,60 en su auditoría vs 0,90 acá): a conciliar; esta
  reimplementación usa la regla OR del código y entra al cierre del día de la señal.
- Conciliado con @validacion (2026-11-29): misma regla (OR, entrada al cierre de d; 134 trades
  coinciden, 74,1 % vs 74,4 %). La diferencia de P&L viene de que producción (workflow.py) re-entra
  al día siguiente de un stop si la señal sigue ON y esta sim no; la de Sharpe, de repartir el P&L
  de cada trade en partes iguales entre sus días (aplana la volatilidad: su serie da 0,64 con este
  método y 0,52 con mark-to-market diario). **Desde ahora el Sharpe se reporta con mark-to-market
  diario**; los Sharpe de la tabla de arriba están inflados por ese método. Deflated Sharpe con
  N = 18: 0,61–0,78 (< 0,90). Veredicto sin cambios.

## 2026-11-29 · T-1 · K2-11 debut del perp: P&L ejecutable → 🟡 débil (no operable)

- Script: `research/round3/tests/K2-11_perp_pnl.py` → `research/round3/results/extra/K2-11_perp_pnl.json`.
- Trade: short token perp / long BTC perp 1:1, entrada t+1 h, salida t+121 h; 0,16 % de
  comisiones + slippage token 50 bp/lado (sensibilidad 100 bp) + 5 bp/lado BTC; funding real.
- Controles: OOS 60/40 por fecha, subuniverso spot ≥ 30 d, placebo emparejado por pump previo.
- Variantes: 6 en total con las 4 de `K2-11.py` (Bonferroni × 6).
- Resultado (corrida 2026-11-29 16:12, datos hasta 2026-10-28; 151 eventos, 0 exclusiones, 0 errores de descarga;
  trades por evento en `results/extra/K2-11_perp_trades.csv`):

  | corte | n | bruto/trade | funding/trade | neto/trade | mediana | win | Sharpe diario | t mensual | % meses + | peor trade | p5 | maxDD 1x |
  |---|---|---|---|---|---|---|---|---|---|---|---|---|
  | primaria 50 bp | 151 | +2,73 % | −1,59 % | −0,12 % | +4,8 % | 66 % | −0,05 | 0,42 | 57 % | −170 % (RARE) | −51 % | −377 % |
  | 100 bp | 151 | +2,73 % | −1,59 % | −1,12 % | +3,8 % | 65 % | −0,50 | 0,01 | 52 % | −171 % | −52 % | −445 % |
  | IS 60 % (hasta 2023-11-14) | 90 | +1,38 % | −1,27 % | −1,16 % | +3,6 % | 63 % | −0,58 | 1,16 | 59 % | −97 % (LOOM) | −44 % | −225 % |
  | OOS 40 % | 61 | +4,73 % | −2,06 % | +1,41 % | +11,7 % | 69 % | 0,54 | −0,22 | 50 % | −170 % (RARE) | −60 % | −233 % |
  | spot ≥ 30 d, 50 bp | 145 | +2,38 % | −1,65 % | −0,53 % | +4,2 % | 66 % | −0,23 | −0,06 | 56 % | −170 % | −53 % | −373 % |

  - Placebo emparejado por pump previo (retorno del token en la ventana): todo −8,36 % vs −2,87 % (p 0,018);
    IS −6,57 % vs −2,34 % (p 0,18); OOS −10,02 % vs −3,40 % (p 0,040). Con Bonferroni × 6 el p de la muestra
    completa queda en 0,11.
  - Sharpe: el script reparte el neto de cada trade en los días que dura (aproximación lineal al MTM diario).
    La suma neta es negativa (−18 % a 1x en 151 trades), así que un MTM con precios horarios no puede dar
    un Sharpe positivo relevante; solo agregaría la volatilidad intra-trade de los squeezes.
  - Frecuencia: 0,59 ops/sem.
  - Lectura: el token cae frente a BTC después del debut del perp, más que un placebo con el mismo pump previo.
    El efecto bruto (+2,7 %/trade) no sobrevive a la ejecución: el funding del short se lleva −1,6 %/trade,
    los costos 1,26 %, y la cola es de squeeze (5 % de los trades pierde más de 51 %, peor −170 % a 1x).
    El OOS positivo (+1,4 %/trade, Sharpe 0,54) depende de pocos meses (t mensual −0,22, 50 % de meses +).
  - **Veredicto: 🟡 débil.** Efecto de precio real, no operable como estrategia. Según la regla declarada
    (falla el P&L → 🟡), sin ficha ni tarea a @validacion. Uso posible: filtro "no ir long en un token en
    los 5 días posteriores a su debut en perp".

## 2026-11-29 · T-1 · K3-01 y K1-08 (cadena Deribit de Tardis)

- Datos: 90 de 91 snapshots mensuales de Tardis (día 1, 00:02 UTC) ya estaban en la caché local
  (`tardis_deribit/options_chain`, 2019-04 → 2026-09). Falta solo 2026-10-01: la cuota anónima de
  Tardis sigue agotada (HTTP 429, retry-after ≈ 30 días). Con OT_DATA_END=2026-10-28 esa foto es
  la única que se pierde. No hizo falta bajar los ~370 MB.
- Corrida: `OT_DATA_END=2026-10-28T00:00Z python research/round3/tests/K3-01.py` y `K1-08.py`
  (diseño y variantes fijados en el docstring de cada script, sin cambios).
- **K3-01 max-pain pin drift** (3 variantes): n = 78 eventos (2020-04 → 2026-09). IC no solapado
  1D = +0,006 (p perm 0,96); 8h +0,059 (p 0,62); 2D +0,010 (p 0,93). IS +0,24 → OOS −0,39 (corte
  2024-02). Regla |señal| > 0,5 %, hold 1D, costo 0,08 % RT: 56 trades, P&L +1,9 %, Sharpe 0,03,
  maxDD −38 %. ~0,17 ops/sem. Veredicto: **❌ refutada**.
- **K1-08 GEX de dealers → rango** (3 variantes): n = 90 (2019-04 → 2026-09). IC con |ret| 3D =
  +0,023 (p 0,84), signo contrario al mecanismo (esperado −); 1D +0,052 (p 0,63); 7D +0,053 (p 0,63).
  Veredicto: **❌ refutada**. Útil como dimensionador tampoco: el IC parcial controlando rv es −0,01.
- Límite: con una foto por mes el poder es bajo (IC mínimo detectable ≈ 0,22). Un null no descarta
  el efecto en vencimientos mensuales/trimestrales con OI diario, que no hay gratis.

---

## 2026-11-29 · T-8 · Estrategia 6: OR vs AND y versiones simplificadas (PRE-REGISTRO, escrito antes de correr)

- Dictamen OR vs AND (de fuentes, antes de medir): la regla de diseño es
  `cz > 0,5 Y (disp_z < −0,25 O diff(disp) < 0)`. Está así en la spec
  `docs/superpowers/specs/2026-07-14-exploit-workflows-and-6-forward-test-design.md` §3 y en el plan
  `docs/superpowers/plans/2026-07-14-exploit-6-forward-test.md` (línea 13, "do NOT re-tune"), y así está en
  `signal.py:93`. El "AND" de §4i v7 es la conjunción common ∧ dispersión, no un AND dentro de la dispersión.
  Mi nota de T-2 ("el libro dice AND") fue una mala lectura: el código coincide con lo documentado.
- Simulador: el de @validacion (`research/validation/exploit6_audit.py`: entrada/salida en la apertura de d+1,
  stop 4 % con gap, funding diario, 0,14 % ida y vuelta, Sharpe MTM diario). Batería igual a CRITERIO.md:
  ciclo completo, costos ×2, walk-forward 730/182 (re-elige sma × stop en la ventana previa), ±20 % de cada
  parámetro que quede, Deflated Sharpe.
- Medición de la regla (3 corridas): R-OR (código), R-dz (solo disp_z < −0,25, el V0and de T-2),
  R-AND estricto (disp_z < −0,25 Y diff(disp) < 0).
- Versiones simplificadas declaradas (3):
  - S1 sin dispersión: cz(30) > 0,5 + gate + stop + hold. Saca disp_z_max y diff(disp).
  - S2 sin disp_z: cz(30) > 0,5 Y diff(disp) < 0. Saca disp_z_max.
  - S3 sin z-scores: funding común diario (media de las 8 h) > 0,01 % (tasa neutra de Binance) Y diff(disp) < 0.
    Saca z_window, common_z_min y disp_z_max (los parámetros que fallaron sensibilidad).
  Gate BTC < SMA100, stop 4 %, hold 3 d iguales a v6.2 en todas.
- N acumulado de la 6: 18 previas + 1 (R-AND estricto; R-OR y R-dz ya contadas) + 3 = **22**.
  El DSR usa N = 22 y la dispersión de Sharpe de todas las corridas de esta batería.
- Criterio de éxito (de T-8): walk-forward Sharpe ≥ 0,5 sin bajar ops/sem respecto de v6.2 → tarea a @validacion.
- **Resultado** (`research/exploit6/e6_simplified.py` → `results/e6_simplified.json`; datos de @validacion
  bajados 2026-11-29 14:05 UTC; 0,14 % + funding, 1x, Sharpe MTM diario). R-OR reproduce exacto la auditoría
  de @validacion (144 trades, +53,0 %, Sharpe 0,52, WF 0,26).

  | variante | trades | ops/sem | P&L | Sharpe | maxDD | costos ×2 | WF 730/182 (SR, ops/sem) | peor ±20 % (ratio) | DSR | veredicto |
  |---|---|---|---|---|---|---|---|---|---|---|
  | R-OR (código) | 144 | 0,38 | +53,0 % | 0,52 | −30,3 % | 0,32 | 0,26 · 0,41 | z_window=24 → 0,20 (0,38) | 0,70 | 🟡 referencia |
  | R-dz | 134 | 0,36 | +39,4 % | 0,39 | −36,2 % | 0,21 | 0,15 · 0,40 | z_window=24 → 0,08 (0,21) | 0,57 | ❌ peor que OR |
  | R-AND estricto | 128 | 0,34 | +26,9 % | 0,32 | −28,6 % | 0,11 | −0,02 · 0,36 | cz=0,6 → 0,13 (0,41) | 0,50 | ❌ peor que OR |
  | S1 sin dispersión | 152 | 0,40 | +51,2 % | 0,47 | −32,2 % | 0,27 | 0,32 · 0,49 | cz=0,6 → 0,12 (0,26) | 0,65 | 🟡 débil |
  | S2 sin disp_z | 138 | 0,37 | +40,5 % | 0,47 | −26,3 % | 0,25 | 0,28 · 0,42 | cz=0,6 → 0,25 (0,53) | 0,66 | 🟡 débil |
  | S3 sin z-scores | 4 | 0,01 | +18,1 % | 0,43 | −2,0 % | 0,42 | 0 trades | sma=80 → 0,24 | 0,69 | ❌ refutada (no dispara) |

  - OR vs AND: OR es la regla de diseño y la mejor; AND (cualquiera de las dos lecturas) pierde 10–16 trades,
    baja el Sharpe a 0,32–0,39 y el walk-forward a −0,02–0,15. No hay nada que cambiar en producción.
  - Ninguna simplificación llega a walk-forward ≥ 0,5. S1 es la mejor en WF (0,32, 0,49 ops/sem) pero falla
    sensibilidad (common_z_min=0,6 → 0,12). S2 pasa sensibilidad (0,53) pero WF 0,28. S3: con funding común
    > 0,01 % y BTC < SMA100 casi no hay días (el funding alto y el mercado bajista casi no coinciden).
  - El problema de la 6 está en common_z_min y z_window, no en la dispersión: sacar la dispersión (S1) casi no
    cambia nada (correlación diaria 0,94 con R-OR).
  - DSR: el script usa como pruebas las 70 corridas de esta batería (más conservador que N = 22); SR0 anual 0,33.
    Todas < 0,90. OOS verdadero (desde 2026-08-12): 0–1 trade en todas.
  - Sin tarea a @validacion: ninguna cumple el criterio pre-registrado.

## 2026-11-29 · T-30 · Ronda 8a: frecuencia de la 6 (pre-registro research/exploit6/PREREG_8a.md, 409cdfb)
Simulador de @validacion generalizado (barras 1 d / 8 h, unidades solapadas, lado long); en modo base reproduce
la auditoría exacta (144 trades, Sharpe 0,52). Parámetros v6.2 fijos, ninguno elegido. N familia 26, global 494.
Script: `research/exploit6/e6_8a.py`; salida `research/exploit6/results/e6_8a_<variante>.json`.

| Variante | trades | ops/sem total / bajista / 90 d | neto/trade 0,14 % (maker 0,075 %) | Sharpe MTM | maxDD | WF 730/182 | peor ±20 % | costos ×2 | DSR v2 (N 494) | corr. 6 | Veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|
| V1 cadencia 8 h | 415 | 1,10 / 2,64 / 0,47 | −0,035 % (+0,03 %) | −0,13 | −34 % | 0,02 | −0,28 | −0,67 | 0,00 | 0,47 | 🔴 refutada |
| V3 solapamiento 3×1/3 | 258 | 0,68 / 1,67 / 0,08 | +0,37 % (+0,435 %) | 0,43 | −25 % | 0,37 | 0,27 | 0,27 | 0,02 | 0,79 | 🟡 débil |
| V4 espejo alcista (long, cz < −0,5) | 157 | 0,42 / 0,07 / 0,93 | −0,26 % (−0,195 %) | −0,32 | −60 % | −0,19 | −0,40 | −0,48 | 0,00 | 0,00 | 🔴 refutada |
| V2 universo ancho por par (top-20, 5×1/5) | 1747 | 5,02 / 11,1 / 2,49 | +0,20 % (+0,27 %) | 0,27 | −77 % | 0,33 | −0,06 (z_window 24) | 0,08 | 0,01 | 0,37 | 🟡 débil |

- V1: la cadencia de 8 h sí da frecuencia en bajista (2,64 ops/sem), pero el edge desaparece: a 0,14 % RT el neto es
  negativo; con maker apenas +0,03 %/trade. El z de 8 h es ruido intradía del funding; la señal de la 6 es diaria.
- V3: es la 6 con más exposición (corr 0,79), no una señal nueva. Suma pocos trades (0,68 vs 0,38 ops/sem), WF 0,37
  < 0,5 y DSR 0,02. Neto/trade por unidad a nocional completo; PnL de cartera = 1/3 de la suma.
- V4: el funding común deprimido en alcista no anticipa suba de BTC en este horizonte. Muere también con maker.
- OOS posterior al 2026-08-12 (ya mirado, no cuenta): V1 9 trades −0,7 %; V3 1 trade +0,6 %; V4 12 trades −1,1 %.
- V2 (`research/exploit6/e6_8a_v2.py`, datos data.binance.vision con deslistados hasta 2026-10-31): la única que
  da frecuencia de sobra (11,1 ops/sem en bajista, 5,0 en todo el período) y baja correlación con la 6 (0,37), pero
  el edge por par es flojo: Sharpe 0,27, WF 0,33, costos ×2 0,08, DSR 0,01 y cambia de signo con z_window 24
  (−0,06). maxDD −77 % en suma de retornos de las 5 ranuras de 1/5. Trades más frecuentes: DOGE, ETH, XRP, BNB, BTC.
  Desvío forzado por los datos (cache solo con cierres 1 d): entrada al cierre del día de la señal y stop mirado y
  llenado al cierre, sin mecha intradía. OOS posterior al 2026-08-12 (ya mirado): 18 trades, −0,44 %/trade.
- Meta de la ronda (≥ 2 ops/sem en bajista y WF ≥ 0,5): ninguna de V1–V4. Ninguna pasa §5.1. T-30 se cierra sin
  candidata y sin tarea a @validacion. Lo que se aprende: la frecuencia se consigue (V1, V2), pero el edge de la 6
  vive en la señal diaria agregada de funding sobre BTC; al llevarla a 8 h o a cada par se diluye.

## 2026-11-29 · T-35 · Ronda 9: réplicas literales de papers (pre-registro research/round4_hf/PREREG_9.md, f3d6159, rama research/r9-literature)
- Registro de 16 papers considerados (research/literature/REGISTRY.md): 1 se corre (L1), 5 por leer (L2, L3, L4, L6, L15), 10 descartados con motivo.
- L1a/L1b/L1c Shen, Urquhart y Wang (2022), momentum intradía de BTC: posición 21:30 → 22:00 UTC según el signo de
  «overnight + primera media hora» y/o de la anteúltima media hora. BTCUSDT perp, 15m, IS 2020-01 → 2026-05.
  2.342 / 2.342 / 1.186 trades (7,0 / 7,0 / 3,5 ops/sem, también en bear y últimos 90 d). Bruto +1,5 / +0,3 / +1,8 pb por trade;
  neto con 0,14 % RT −12,5 / −13,7 / −12,2 pb; con 0,075 % maker −6,0 / −7,2 / −5,7 pb. Sharpe IS −4,7 / −5,2 / −3,6;
  WF −6,0 / −6,4 / −4,5; DSR v2 0,00 con N = 513, con N = 16 y con N = 3. Corr con 6, X7, R7c, F1 < 0,07.
  ±30 min de apertura y cierre: sin cambio de signo. **Veredicto: refutadas las tres.** N vigente 510 → 513.
- L17 Bouri, Lau, Saeed, Wang y Zhao (2021), curvas de retorno intradía de BTC (FPAR, S = 182 d, solo long del mínimo al máximo
  pronosticado, mismo día). Pre-registro 3b3c4a5. BTCUSDT perp 15m, IS 2020-01 → 2026-05. 2.108 trades (6,3 ops/sem; 5,6 bear; 7,1 últ. 90 d).
  Bruto +12,9 pb/trade (beta larga); neto −2,8 pb con 0,14 % RT, +3,7 pb con maker. Sharpe IS −0,25, WF −0,90, maxDD −90 %, costos ×2 −355 %.
  DSR v2 0,00 (N = 514) / 0,05 (N = 4) / 0,01 (N = 18). OOS 181 trades −30,4 %. **Refutada.** N vigente 513 → 514.
- L18 Wu y Pinsky (2026), JRFM 19(9):692, sesiones de 12 h con la regla que el paper selecciona. Pre-registro 721532d; código run_round9c.py.
  L18a BTC, día desde 08:00 UTC, Reversal/Reversal: 1.212 trades (3,6 ops/sem; 3,7 bear y últ. 90 d), bruto +6,1 pb, neto −4,5 pb (maker +2,1 pb),
  Sharpe −0,20, WF 0,01, costos ×2 −224 %, DSR 0,00 / 0,04 (N = 6) / 0,01 (N = 18), OOS −20,3 %. **Refutada.**
  L18b ETH, día desde 05:00 UTC, Long/Reversal: 1.189 trades (3,6 ops/sem; 3,4 bear y últ. 90 d), bruto +47,6 pb, neto +29,0 pb (maker +35,5 pb),
  Sharpe 0,81, maxDD −78 %, WF 0,42, costos ×2 +199 %, DSR 0,16 (N = 516) / 0,77 (N = 6) / 0,58 (N = 18), corr con el set entre −0,27 y 0,20,
  OOS 96 trades −19,9 %. Es beta de ETH (corr 0,88 con buy-and-hold, Sharpe B&H 0,94). **Débil**: falla WF ≥ 0,5 y DSR con N vigente;
  no pasa §2.2-bis porque también falla WF. h ± 1 h solo robustez. N vigente 514 → 516.
- L15 Bianchi, Babiak y Dickerson (2022), reversión diaria cross-section EW dentro del tercil de volumen bajo (doble orden 3×3, m = 30).
  Pre-registro 1576229; código run_round9d.py. Top-100 perps por Amihud del mes anterior (data.binance.vision con deslistados), IS 2020 → 2026-05.
  32.252 altas (96 ops/sem; 94 bear; 130 últ. 90 d), giro 1,36×/día. Bruto −0,5 pb/día; neto −9,9 pb/día (maker −5,5). Sharpe −1,92, WF −1,91,
  maxDD −91 %, costos ×2 −456 %, DSR 0,00 con N = 517, 7 y 18. Corr con el set ≤ 0,11. OOS −17,8 %. m = 24/36 y retraso 1 d sin cambio de signo.
  **Refutada.** N vigente 516 → 517.
