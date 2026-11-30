# Pre-registro · Investigación familia #5 · Flujos DeFi (DefiLlama) · F1-F3

Escrito el 2026-11-30 06:20 UTC, antes de bajar los datos y de correr ningún backtest. Cola en memory/decisiones/busqueda-continua.md (punto 5: TVL, préstamos y liquidaciones en Aave/Compound, volumen DEX vs CEX). Tarea T-57.

## Qué ya se probó (no se repite)
- On-chain de exchanges (O1-O8, 5B): netflows, reservas, stablecoins a exchanges, mineros. Refutadas.
- 7H mapa estimado de liquidaciones (K1, K2): refutadas.
- Ninguna ronda usó TVL, fees de protocolos ni volumen DEX.

## Datos
- DefiLlama API pública sin key: `/v2/historicalChainTvl/{chain}` (TVL diario por cadena), `/summary/fees/{protocol}?dataType=dailyFees` (fees diarios por protocolo), `/overview/dexs/{chain}` (volumen DEX diario por cadena).
- Precio, volumen (qvol) y funding: `~/.cache/opentrading_round5/allperps_daily.pkl` (cierre diario 00:00 UTC, 2020-01-01 → 2026-10-31).
- **Riesgo declarado**: DefiLlama corrige series hacia atrás (adaptadores nuevos, backfill). No hay versión point-in-time gratis. Se mitiga con 48 h de retraso y con la regla de entrada de abajo; si el placebo o la OOS no confirman, se atribuye a esto y no se ajusta nada.
- Universo fijo (Binance USDT-M con perp en el pickle), escrito en `fetch_defillama.py`:
  - Cadenas (F1, F3): ETH, SOL, BNB, AVAX, TRX, ADA, DOT, NEAR, SUI, APT, ARB, OP, TON, SEI, INJ, FTM/S (una serie Fantom→Sonic), POL/MATIC (una serie Polygon), ATOM, ALGO, HBAR, TIA, STX, KAVA, CELO, ZK, STRK, BERA, HYPE.
  - Protocolos (F2): UNI, AAVE, MKR, LDO, CRV, COMP, SUSHI, DYDX, GMX, PENDLE, JUP, RAY, CAKE, SNX, 1INCH, BAL, YFI, ENA, ETHFI, JTO, MORPHO, EIGEN.
- Una moneda entra el día que tiene perp con precio y ≥ 120 días de serie DefiLlama con valor > 0. Mínimo 8 monedas vivas para operar.

## Retraso de publicación
El dato del día t se usa al cierre de t+2 (00:00 UTC de t+3): 48 h de margen por publicación tardía y correcciones del primer día.

## Mecanismo
- F1: capital que entra a la DeFi de una cadena (más allá de lo que explica el precio del token) compra el token nativo para gas y colateral y anticipa demanda; el mercado de perps lo incorpora con retraso porque el dato no está en las pantallas de trading.
- F2: los fees son flujo de caja (o proxy de uso) de un token DeFi; momentum de fundamentales (análogo a earnings momentum) se incorpora lento en tokens poco seguidos.
- F3: volumen DEX que crece más que el volumen del token en Binance indica uso real de la cadena frente a especulación en CEX: largo uso, corto especulación.

## Señales
- Flujo TVL: FT_i,t = log(TVL_t / TVL_{t−L}) − log(P_t / P_{t−L}) (P = cierre del perp nativo).
- Crecimiento de fees: G_i,t = log(Σ fees últimos L días / Σ fees de los L días previos).
- DEX vs CEX: X_i,t = log(media DEX L días / mediana DEX 90 días previos) − log(media qvol perp L días / mediana qvol 90 días previos).

## Hipótesis (todas sección cruzada, rebalanceo semanal el lunes 00:00 UTC, neutrales en dólares, 0,5 de nocional por pata, igual peso, mantener 7 días)
**F1** largo el grupo de mayor FT, corto el de menor FT. Variantes: L ∈ {7, 28} × grupo ∈ {quintil, tercil} → 4.
**F2** largo el grupo de mayor G, corto el de menor G. Variantes: L ∈ {7, 28} × grupo ∈ {quintil, tercil} → 4.
**F3** largo el grupo de mayor X, corto el de menor X. Variantes: L ∈ {7, 28} × grupo ∈ {quintil, tercil} → 4.

**Total: 12 reglas → N vigente 823 → 835.**
Robustez que no suma: ±20 % de L de cada elegida; placebo de 200 permutaciones (señal barajada entre monedas cada semana).

## Préstamos y liquidaciones Aave/Compound
Fuera de esta tanda por datos: DefiLlama no da una serie diaria gratis de liquidaciones ni de utilización por protocolo con historia; los subgraphs de The Graph piden key del gateway. Se pide por access_request si F1-F3 dan algo que lo justifique; si no, queda «sin datos» con este motivo. No suma al N.

## Convenciones (CRITERIO §5.1 y busqueda-continua)
- IS: desde el primer día operable hasta 2026-05-31. OOS: 2026-06-01 → 2026-10-31, no se mira al elegir.
- Costos 0,14 % ida y vuelta por pata + funding real. Sharpe MTM diario √365.
- Veredicto: WF 730/182 Sharpe ≥ 0,7, OOS > 0, costos×2 > 0, ±20 % sin cambio de signo, sin las 10 mejores semanas > 0, mitades > 0, DSR v2 con N vigente al correr, placebo p < 0,05. Edge = pasa todo; débil = WF ≥ 0,7 y OOS > 0 pero falla alguna otra; refutada = el resto.
- Si el signo del mecanismo sale al revés, es refutada aunque gane.

## Techo de frecuencia (declarado antes de correr)
1 rebalanceo/semana por hipótesis con 4-12 patas: hasta 3 ops/semana si las tres pasaran.

## Qué no se hace
- No se cambian reglas ni el universo tras ver resultados; no se mira OOS al elegir; no se toca código de ejecución ni configuración de producción.
