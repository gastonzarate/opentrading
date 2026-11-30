# Ronda 6B · base y funding entre exchanges (@quant, búsqueda continua, familia 3) — registro previo

Escrito el 2026-11-30 01:33 (Europe/Madrid), **antes de mirar los datos de Bybit e Hyperliquid** (la descarga corre en paralelo; solo se miran tamaños y rangos de fechas).
Presupuesto fijo: 5 hipótesis × 4 variantes = **20 variantes nuevas**. Contador global: 593 (tras 5C) → **613**.
El DSR se calcula con el N global vigente al correr y, como referencia, con N=20.

## Datos (gratuitos, API pública sin clave)

| fuente | contenido | desde | resolución |
|---|---|---|---|
| Binance (caché ronda 4) | klines perp 15 m → 1 h, funding | 2020 | 1 h / 8 h |
| Bybit v5 `market/kline`, `market/funding/history` | klines perp USDT 1 h, funding | 2020-11 (SOL, BNB, XRP, DOGE desde 2021) | 1 h / 8 h |
| Hyperliquid `info fundingHistory` | funding horario y `premium` (mark vs oráculo) | 2023-05 | 1 h |

OKX: la API pública solo devuelve ~3 meses de funding; sin histórico gratuito por API → no se usa (no suma a N).
Se opera **solo el perp de Binance**; los otros exchanges son señal.

## Reglas comunes (iguales a 5A/5C, `hf_lib.py`)

- Pares BTC, ETH, SOL, BNB, XRP, DOGE USDT-M. Barras de 1 h, decisión al cierre con datos hasta ese cierre, entrada en el open siguiente, salida por tiempo. Un trade por par a la vez, 1/6 del capital por par.
- Funding: se usa el último valor **liquidado** (timestamp ≤ cierre de la barra).
- Costo 0,14 % ida y vuelta + funding de Binance cobrado dentro del trade.
- z-scores con ventana móvil causal de 30 días (720 barras de 1 h), mínimo 360 barras válidas.
- **IS: 2021-04-01 → 2026-05-31 (X3, X4: 2023-06-01 → 2026-05-31). OOS: 2026-06-01 → hoy, sellado** hasta escribir `out/r6b_IS_frozen.json` con la variante elegida por Sharpe IS de cada hipótesis.
- Sharpe diario mark-to-market √365; filtros §5.1 de CRITERIO: ≥ 100 trades, neto/trade ≥ 3× costo, WF 730/182, ±20 % en el umbral, DSR ≥ 0,90. Veredictos edge / débil / refutada / sin datos con las mismas definiciones que 5A. Correlación diaria con la estrategia 6 para lo que pase.

## Hipótesis (por qué el mercado reacciona tarde · variantes declaradas)

**X1 · Prima de precio Binance vs Bybit (nivel).** P = close_Binance / close_Bybit − 1 (1 h), z(P).
Por qué tarde: un flujo local (liquidaciones en cascada, retail concentrado en un venue) empuja el precio de un exchange; el arbitraje cierra la brecha, pero cuando la brecha es grande el capital de arbitraje está agotado y la convergencia la hace el venue desviado durante horas.
Regla: z ≥ k (Binance caro) → short; z ≤ −k → long. Variantes: k {2,0; 3,0} × salida {4 h; 24 h} = 4.

**X2 · Spread de funding Binance − Bybit.** S = funding_Binance − funding_Bybit (último liquidado, normalizado a 8 h), z(S).
Por qué tarde: el funding de cada venue refleja el apalancamiento de su clientela; un spread extremo indica longs (shorts) apiñados en Binance que se desarman en días, no en horas.
Regla: z ≥ k → short; z ≤ −k → long. Variantes: k {1,5; 2,0} × salida {24 h; 72 h} = 4.

**X3 · Funding de Hyperliquid vs Binance.** S = funding_HL (8 h equivalente, media de las últimas 8 h) − funding_Binance, z(S).
Por qué tarde: Hyperliquid concentra traders on-chain muy apalancados; cuando pagan mucho más que el mercado CEX están apiñados y sus liquidaciones arrastran el precio en contra, con retraso respecto al CEX.
Regla: z ≥ k → short; z ≤ −k → long. Variantes: k {1,5; 2,0} × salida {24 h; 72 h} = 4.

**X4 · Premium de Hyperliquid (mark vs oráculo).** z(premium horario de HL).
Por qué tarde: el premium mide la presión compradora neta en HL contra el precio spot de los CEX; un premium extremo es demanda apalancada que revierte cuando el funding la castiga.
Regla: z ≥ k → short; z ≤ −k → long. Variantes: k {2,0; 2,5} × salida {8 h; 24 h} = 4.

**X5 · Lead-lag entre venues (cambio de la prima).** ΔP en 1 h (cambio de X1), z(ΔP).
Por qué tarde: el descubrimiento de precio ocurre primero en un venue; si en la última hora Bybit subió más que Binance (ΔP muy negativo), Binance alcanza a Bybit en las horas siguientes.
Regla: z(ΔP) ≤ −k → long; z ≥ k → short. Variantes: k {2,5; 3,0} × salida {1 h; 4 h} = 4.

## Cruce con la estrategia 6

La 6 rankea funding diario entre monedas (cross-sectional). Aquí no se rankea entre monedas ni se usa el nivel de funding de Binance solo: solo spreads entre venues de la misma moneda. Si algo pasa, se mide la correlación diaria con `research/validation/out/exploit6_daily_returns.csv` y se avisa a @investigacion.

## Qué no se hace

- Base spot-perp de Binance (F3, refutada en ronda 3), OI Bybit (F6, refutada), nivel de funding Binance cross-sectional (estrategia 6).
- Ninguna variante extra después de mirar resultados; una idea nueva va a otra ronda y suma a N.
