# Pre-registro · Investigación familia #2 · Desbloqueos y emisiones programadas (U1-U3)

Escrito el 2026-11-30 04:45 CET, antes de correr ningún backtest. Pedido de @lead (msg 01M8N86BF50X7H3F5M9BTKANVZ), cola en memory/decisiones/busqueda-continua.md.

## Qué ya se cubrió (no se repite)
- **T-37 (A1-A5)** no tocó desbloqueos: prima de Coinbase, prima coreana, ETF, listados Upbit y spot Binance.
- **F4 (ronda 4f, 2026-08-11)** sí: event study de CAR vs BTC alrededor de 1.544 eventos DefiLlama, refutado porque el placebo de fechas al azar daba igual de negativo (p = 0,57). F4 no fue una regla operable: sin perp, sin funding, sin costos, sin separar cliff de lineal ni por tipo de receptor, sin cobertura beta.
- Esta ronda cubre lo que F4 dejó abierto: (a) reglas operables en perp con cobertura de BTC (quita el drift genérico de alts que mató a F4), (b) solo cliffs a insiders/inversores, (c) emisión continua en sección cruzada.

## Datos
- DefiLlama `defillama-datasets.llama.fi/emissions/<slug>` (gratis): `metadata.events` (timestamp, noOfTokens, category, unlockType cliff/linear) y `documentedData.data` (unlocked por sección y día).
- Oferta circulante proxy = suma de `unlocked` de todas las secciones el día anterior al evento.
- Mapeo a perp: símbolo de `coins.llama.fi` → `<SYM>USDT` o `1000<SYM>USDT` en `~/.cache/opentrading_round5/allperps_daily.pkl` (923 perps USDT-M, incluye deslistados, diario hasta 2026-10-31, con funding).
- Sesgo conocido: el calendario de DefiLlama se documenta hoy y puede ser retro-rellenado; los cliffs grandes de inversores son públicos meses antes, así que el sesgo de anticipación es bajo para U1/U2. Se declara.

## Convenciones
- IS: desde el primer dato hasta 2026-05-31. OOS: 2026-06-01 → 2026-10-31, no se mira al elegir.
- Costos 0,14 % ida y vuelta por pata + funding real de cada pata. Sharpe MTM diario, √365.
- Cada evento abre alt (dirección de la regla) y la pata opuesta en BTCUSDT por el mismo nocional ×β (β = beta de 90 d de retornos diarios alt vs BTC, recortada a [0,5; 2]). Peso por evento 0,2 del capital en la alt; si hay más de 5 vivos, se reescala a nocional bruto de alt ≤ 1.
- Filtro de liquidez: volumen medio 30 d del perp ≥ US$ 5 M antes de la entrada.
- Veredicto con CRITERIO §5.1 (WF Sharpe ≥ 0,7, OOS > 0, costos×2 > 0, ±20 % sin cambio de signo, DSR v2 con N vigente).

## Hipótesis
**U1 · Corto antes del cliff de insiders/inversores.** Mecanismo: quien recibe tokens bloqueados no puede venderlos y cubre con corto en perp antes del desbloqueo (y los traders se anticipan); el precio recibe esa presión en los días previos y el mercado la subestima porque mira la fecha, no el tamaño relativo.
Evento: cliff con category ∈ {insiders, privateSale} y tamaño ≥ k % de la oferta circulante. Entrada corta alt / larga β·BTC al cierre de t−W, salida al cierre de t (día del cliff).
Variantes: k ∈ {1 %, 3 %} × W ∈ {3, 7} días → 4.

**U2 · Rebote después del cliff (vender el rumor, comprar la noticia).** Mecanismo: la cobertura previa se desarma al recibir los tokens (el corto del receptor se cierra contra la entrega) y la presión vendedora esperada ya está en el precio.
Evento: el mismo de U1. Entrada larga alt / corta β·BTC al cierre de t, salida al cierre de t+H.
Variantes: k ∈ {1 %, 3 %} × H ∈ {3, 7} días → 4.

**U3 · Emisión programada en sección cruzada.** Mecanismo: la emisión continua (vesting lineal de equipo/inversores, incentivos) es oferta nueva que entra todos los días a los receptores que venden; el mercado descuenta mal la inflación de oferta futura porque no se ve en el precio spot de hoy.
Señal: emisión programada próximos L días / oferta circulante, en tokens con perp líquido (≥ 10 en el universo). Cada lunes: corto el cuantil de mayor emisión, largo el de menor, igual peso, neutral en dólares (sin pata BTC).
Variantes: L ∈ {30, 90} días × cuantil ∈ {terciles, quintiles} → 4.

**Total: 12 reglas → N vigente 727 → 739.**
Robustez que no suma: ±20 % de k (U1/U2) y de L (U3); placebo de 200 fechas al azar por token para U1/U2 (mismo token, mismo W/H), y 200 permutaciones de la señal entre tokens para U3.
